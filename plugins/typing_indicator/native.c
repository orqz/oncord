// SPDX-License-Identifier: GPL-3.0-or-later
// TypingIndicator: three dots after a server channel's name in the channel list while someone types
// there. native-typing-indicator.txt: "channel id<TAB>how
// many".

// The list has two kinds of rows, and a tick (redraw.h) has them drawn again when typing starts or
// stops:
//   text, threads, forums  TI_ROW draws one from a struct, and gets a copy with another name.
//                          TI_LIST says which row it is, TI_REVS whose list. The list keeps it
//                          until TI_TOUCH.
//   voice and stage        a view each: TI_RENDER remembers which, TI_BUILD reads the channel id
//                          from the props, TI_LABEL adds the dots at the name's call site

// The new name is an Arc<str> of ours, never freed: its count is too high for Phoenix's releases to
// reach zero. The Arc Phoenix passed in is released once; its caller holds another reference.

#include "../../preload/native/chat_rows.h"
#include "../../preload/native/redraw.h"
#include "native.addr.h"

#define TI_NAME "TypingIndicator"
#define TI_FILE "native-typing-indicator.txt"
#define TI_DOTS " \xe2\x80\xa2\xe2\x80\xa2\xe2\x80\xa2"   // " •••" (UTF-8)
#define TI_ROWS 1024                    // rows remembered (power of two)
#define TI_LONG 24                      // a longer name gets its dots in front: its end is cut off
#define TI_ARCS 4096                    // names made, at most (each kept for good)
#define TI_STATIC 0x18                  // a SharedString's first byte: text built into Phoenix,
#define TI_SHARED 0x19                  // or an Arc<str>; below that, a short text's length
#define TI_FOREVER (1ull << 62)         // our Arcs' count: never released to 0

typedef void *(*ti_render_fn)(void *out, void *row, void *window, void **cx);
typedef void *(*ti_build_fn)(void *out, const uint8_t *props, void *window, void *cx);
typedef void *(*ti_label_fn)(void *out, void *builder, uint64_t *arc, size_t len);

// What a list keeps about its rows: a key each, and a number that changes when the row must be made
// again
struct ti_rev {
    uint64_t key, rev;
};
struct ti_revs {
    size_t cap;
    const struct ti_rev *rows;
    size_t count;
};
typedef void (*ti_touch_fn)(void *list, const uint64_t *rows, size_t count);
typedef struct ti_revs *(*ti_revs_fn)(const uint32_t *view, void *app);
typedef void *(*ti_list_fn)(void *out, void *list, void *app, size_t i);
typedef void *(*ti_row_fn)(const uint8_t *row, void *a, void *b, void *c, void *d, void *e, void *f);

static ti_touch_fn ti_touch;
static ti_revs_fn ti_orig_revs;
static ti_list_fn ti_orig_list;
static ti_row_fn ti_orig_row;
static ti_render_fn ti_orig_render;
static ti_build_fn ti_orig_build;
static ti_label_fn ti_orig_label;
static uintptr_t ti_name_site;
static struct cr_table *ti_table;

// The row view being drawn (TI_RENDER) and its channel (TI_BUILD); 0 outside them. UI thread only.
static void **ti_cx;
static uint64_t ti_channel;
// The list that last asked for its rows' numbers (TI_REVS), its view and App, and the row it makes
// now (TI_LIST), -1 outside one
static struct ti_revs *ti_revs;
static uint32_t ti_list_id[2];
static void *ti_list_app;
static size_t ti_item = (size_t)-1;

// id: the channel's for a row that is a view, the row's key in its list if not.
struct ti_row {
    uint64_t id, channel;
    void *app;
    uint32_t lo, hi;
    uint8_t dots, stale;
};
static struct ti_row ti_rows[TI_ROWS];
static size_t ti_nstale;                // rows the tick wants made again

static size_t ti_slot(uint64_t id) { return (size_t)((id * 0x9e3779b97f4a7c15ull) >> 23) & (TI_ROWS - 1); }

// The slot for a row. If the short probe finds none free, the first one is reused.
static struct ti_row *ti_row(uint64_t id) {
    size_t i = ti_slot(id);
    for (int k = 0; k < 8; k++, i = (i + 1) & (TI_ROWS - 1))
        if (ti_rows[i].id == id || !ti_rows[i].id) return &ti_rows[i];
    return &ti_rows[ti_slot(id)];
}

// Is the channel in the file ?
static int ti_typing(uint64_t channel) { return cr_get(ti_table, channel) != NULL; }

// An Arc<str> holding text (strong, weak, bytes), made once per text.
struct ti_arc {
    uint64_t fnv;
    size_t len;
    uint64_t *arc;
};
static struct ti_arc ti_arcs[TI_ARCS];
static size_t ti_narcs;

static uint64_t *ti_arc_of(const char *text, size_t len) {
    uint64_t h = 0xcbf29ce484222325ull;
    for (size_t i = 0; i < len; i++) h = (h ^ (uint8_t)text[i]) * 0x100000001b3ull;
    for (size_t i = 0; i < ti_narcs; i++)
        if (ti_arcs[i].fnv == h && ti_arcs[i].len == len && !memcmp(ti_arcs[i].arc + 2, text, len))
            return ti_arcs[i].arc;
    if (ti_narcs == TI_ARCS) return NULL;
    uint64_t *a = malloc(16 + len + 1);
    if (!a) return NULL;
    a[0] = TI_FOREVER;
    a[1] = 1;
    memcpy(a + 2, text, len);
    ((char *)(a + 2))[len] = 0;
    ti_arcs[ti_narcs++] = (struct ti_arc){h, len, a};
    return a;
}

// The name with the dots, as an Arc of ours; NULL to leave it as it is.
static uint64_t *ti_dotted(const char *name, size_t len) {
    char buf[256];
    size_t dots = sizeof TI_DOTS - 1;
    if (len + dots > sizeof buf) return NULL;
    if (len > TI_LONG) {                            // "••• name"
        memcpy(buf, &TI_DOTS[1], dots - 1);
        buf[dots - 1] = ' ';
        memcpy(buf + dots, name, len);
    } else {                                        // "name •••"
        memcpy(buf, name, len);
        memcpy(buf + len, TI_DOTS, dots);
    }
    return ti_arc_of(buf, len + dots);
}

// The same for a SharedString: its first byte is the length of a short text that follows, or says
// that a pointer (+ 8) and a length (+ 0x10) do. The one written is ours, so nothing needs to
// release it.
static void ti_dot_name(uint8_t *name) {
    size_t len = name[0];
    const char *text = (const char *)name + 1;
    if (len > TI_SHARED) return;
    if (len >= TI_STATIC) {
        text = *(const char *const *)(name + 8) + (len == TI_SHARED ? 16 : 0);
        len = *(const size_t *)(name + 0x10);
    }
    uint64_t *arc = ti_dotted(text, len);
    if (!arc) return;
    name[0] = TI_SHARED;
    *(uint64_t **)(name + 8) = arc;
    *(size_t *)(name + 0x10) = len + sizeof TI_DOTS - 1;
}

static __attribute__((used)) void *ti_label(void *out, void *builder, uint64_t *arc, size_t len) {
    if ((uintptr_t)__builtin_return_address(0) != ti_name_site || !ti_channel)
        return CALL_OUT(ti_orig_label, out, builder, arc, len);
    int dots = native_on(TI_NAME) && ti_typing(ti_channel);
    if (ti_cx) {
        struct ti_row *r = ti_row(ti_channel);
        *r = (struct ti_row){ti_channel, ti_channel, ti_cx[0], ((uint32_t *)ti_cx)[2], ((uint32_t *)ti_cx)[3],
            (uint8_t)dots, 0};
    }
    uint64_t *ours = dots && arc ? ti_dotted((const char *)(arc + 2), len) : NULL;
    if (!ours) return CALL_OUT(ti_orig_label, out, builder, arc, len);
    __atomic_fetch_sub(&arc[0], 1, __ATOMIC_RELEASE);        // the caller moved its reference to us
    __atomic_fetch_add(&ours[0], 1, __ATOMIC_RELAXED);       // the one we pass on
    return CALL_OUT(ti_orig_label, out, builder, ours, len + sizeof TI_DOTS - 1);
}

static __attribute__((used)) void *ti_build(void *out, const uint8_t *props, void *window, void *cx) {
    uint64_t was = ti_channel;
    ti_channel = props ? *(const uint64_t *)(props + TI_PROPS_ID) : 0;
    void *r = CALL_OUT(ti_orig_build, out, props, window, cx);
    ti_channel = was;
    return r;
}

// A text channel's row. TI_ROW only reads the row, so a copy with another name does.
static __attribute__((used)) void *ti_text_row(const uint8_t *row, void *a, void *b, void *c, void *d, void *e,
    void *f) {
    uint64_t channel = *(const uint64_t *)(row + TI_ROW_ID);
    int dots = native_on(TI_NAME) && ti_typing(channel);
    if (ti_revs && ti_item < ti_revs->count) {
        uint64_t key = ti_revs->rows[ti_item].key;
        *ti_row(key) = (struct ti_row){key, channel, ti_list_app, ti_list_id[0], ti_list_id[1], (uint8_t)dots, 0};
    }
    uint64_t copy[TI_ROW_SIZE / 8];
    if (dots) {
        memcpy(copy, row, sizeof copy);
        ti_dot_name((uint8_t *)copy + TI_ROW_NAME);
        row = (const uint8_t *)copy;
    }
    return ti_orig_row(row, a, b, c, d, e, f);
}

static __attribute__((used)) void *ti_list(void *out, void *list, void *app, size_t i) {
    size_t was = ti_item;
    ti_item = i;
    void *r = CALL_OUT(ti_orig_list, out, list, app, i);
    ti_item = was;
    return r;
}

// Asked for by the list before it draws. The struct is in the list's view, which TI_TOUCH needs.
static struct ti_revs *ti_list_revs(const uint32_t *view, void *app) {
    rd_start();
    struct ti_revs *revs = ti_orig_revs(view, app);
    ti_revs = revs;
    ti_list_app = app;
    ti_list_id[0] = view[0];
    ti_list_id[1] = view[1];
    if (!revs || !ti_nstale) return revs;
    for (uint64_t i = 0; i < revs->count; i++) {
        struct ti_row *r = ti_row(revs->rows[i].key);
        if (r->id != revs->rows[i].key || !r->stale) continue;
        r->stale = 0;
        ti_nstale--;
        ti_touch((uint8_t *)revs - TI_VIEW_REVS, &i, 1);
    }
    return revs;
}

static __attribute__((used)) void *ti_render(void *out, void *row, void *window, void **cx) {
    rd_start();
    void **was = ti_cx;
    ti_cx = cx;
    void *r = CALL_OUT(ti_orig_render, out, row, window, cx);
    ti_cx = was;
    return r;
}

// Re-read the file and redraw the rows whose dots changed.
static void ti_tick(void) {
    if (!ti_table) return;
    cr_reload(ti_table);
    int live = native_on(TI_NAME);
    ti_nstale = 0;
    for (size_t i = 0; i < TI_ROWS; i++) {
        struct ti_row *r = &ti_rows[i];
        if (!r->id) continue;
        int want = live && ti_typing(r->channel);
        if (want != r->dots) r->stale = r->id != r->channel;
        ti_nstale += r->stale;
        if (want == r->dots) continue;
        r->dots = (uint8_t)want;       // so it's asked for once; the draw sets it again
        if (rd_notify && r->app) rd_notify(r->app, r->lo, r->hi);
    }
}

#if NATIVE_MAC
// arm64: all three return through x8. Each stub makes that the first argument and branches, so
// ti_label still sees Phoenix's return address.
#define TI_STUB(name, target) \
    __asm__(".text\n.p2align 2\n.private_extern _" #name "\n_" #name ":\n" \
            "    mov x3, x2\n    mov x2, x1\n    mov x1, x0\n    mov x0, x8\n    b _" #target "\n"); \
    void name(void)
TI_STUB(oncord_ti_label_stub, ti_label);
TI_STUB(oncord_ti_build_stub, ti_build);
TI_STUB(oncord_ti_render_stub, ti_render);
TI_STUB(oncord_ti_list_stub, ti_list);
#define TI_D(name) ((void *)oncord_ti_##name##_stub)
#else
#define TI_D(name) ((void *)ti_##name)
#endif

static void ti_install(const struct native_build *b) {
    if (!b->fn[TI_LABEL].addr || !b->data[TI_NAME_SITE].addr) return;
    ti_table = cr_table(TI_FILE);
    ti_name_site = base + b->data[TI_NAME_SITE].addr + b->data[TI_NAME_SITE].len;
    ti_touch = (ti_touch_fn)NATIVE_AT(b, TI_TOUCH);
    ti_orig_label = (ti_label_fn)native_hook(b, TI_LABEL, TI_D(label));
    if (ti_orig_label) ti_orig_build = (ti_build_fn)native_hook(b, TI_BUILD, TI_D(build));
    if (ti_orig_build) ti_orig_render = (ti_render_fn)native_hook(b, TI_RENDER, TI_D(render));
    if (ti_orig_render) ti_orig_row = (ti_row_fn)native_hook(b, TI_ROW, (void *)ti_text_row);
    if (ti_orig_row) ti_orig_list = (ti_list_fn)native_hook(b, TI_LIST, TI_D(list));
    if (ti_orig_list) ti_orig_revs = (ti_revs_fn)native_hook(b, TI_REVS, (void *)ti_list_revs);
    if (!ti_orig_revs) {
        fprintf(stderr, "[oncord] " TI_NAME ": couldn't hook the channel rows, off\n");
        return;
    }
    if (b->fn[TI_NOTIFY].addr) rd_set_notify(NATIVE_AT(b, TI_NOTIFY));
#if NATIVE_LINUX
    if (b->fn[TI_WAIT].addr) rd_set_wait(b, TI_WAIT);   // the tick, hooked once for all plugins
#endif
    rd_on_tick(ti_tick);
    LOG(TI_NAME ": dots on channel rows\n");
}

NATIVE_PLUGIN(typing_indicator, "TypingIndicator", TI_BUILDS, TI_NFN, TI_NDATA, ti_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&typing_indicator)
