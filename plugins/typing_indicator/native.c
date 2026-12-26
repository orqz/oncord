// SPDX-License-Identifier: GPL-3.0-or-later
// Three dots after a server channel's name in the channel list while someone types there, and their
// pictures at the end of the row. native-typing-indicator.txt: channel id<TAB>how many (0: no
// dots), and the addresses of up to three pictures, a space before each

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
#include "../../preload/native/pictures.h"
#include "../../preload/native/redraw.h"
#include "native.addr.h"

#define TI_NAME "TypingIndicator"
#define TI_FILE "native-typing-indicator.txt"
#define TI_DOTS " \xe2\x80\xa2\xe2\x80\xa2\xe2\x80\xa2"
#define TI_ROWS 1024
#define TI_LONG 110                     // px: a wider name gets its dots in front, its end is cut off in a narrow list
#define TI_ARCS 4096
#define TI_FACE 16.0f
#define TI_FACES_RIGHT 36.0f
#define TI_SHORT 18                     // characters of a longer name that stay when there are pictures
#define TI_NAME_LEFT 44.0f
#define TI_DOTS_WIDE 24.0f
#define TI_STATIC 0x18                  // a SharedString's first byte: text built into Phoenix,
#define TI_SHARED 0x19                  // or an Arc<str>; below that, a short text's length
#define TI_FOREVER (1ull << 62)         // our Arcs' count: never released to 0

typedef void *(*ti_render_fn)(void *out, void *row, void *window, void **cx);
typedef void *(*ti_build_fn)(void *out, const uint8_t *props, void *window, void *cx);
typedef void *(*ti_label_fn)(void *out, void *builder, uint64_t *arc, size_t len);

// A key each, and a number that changes when the row must be made again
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
    uint32_t look;
    uint8_t stale;
};
static struct ti_row ti_rows[TI_ROWS];
static int ti_can_draw;
static size_t ti_nstale;
static uint64_t ti_changes;

static size_t ti_slot(uint64_t id) { return (size_t)((id * 0x9e3779b97f4a7c15ull) >> 23) & (TI_ROWS - 1); }

// If the short probe finds none free, the first one is reused.
static struct ti_row *ti_row(uint64_t id) {
    size_t i = ti_slot(id);
    for (int k = 0; k < 8; k++, i = (i + 1) & (TI_ROWS - 1))
        if (ti_rows[i].id == id || !ti_rows[i].id) return &ti_rows[i];
    return &ti_rows[ti_slot(id)];
}

static const char *ti_typing(uint64_t channel) { return native_on(TI_NAME) ? cr_get(ti_table, channel) : NULL; }

static uint32_t ti_look(const char *who) {
    uint32_t h = 0x811c9dc5u;
    if (!who) return 0;
    for (; *who; who++) h = (h ^ (uint8_t)*who) * 0x01000193u;
    return h | 1;
}

// strong, weak, bytes; made once per text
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

static float ti_width(const char *text, size_t len) {
    float px = 0;
    for (size_t i = 0; i < len; i++) {
        uint8_t c = (uint8_t)text[i];
        if (c < 0x20 || (c >= 0x80 && c < 0xc0)) continue;
        if (c >= 0xe3) px += 20;
        else if (strchr("iljI|.,:'!", c)) px += 5;
        else if (strchr("ftr- ()", c)) px += 6.5f;
        else if (c == 0xe2 || strchr("mwMW@", c)) px += 13;
        else px += c >= 'A' && c <= 'Z' ? 11.5f : 9;
    }
    return px;
}

static uint64_t *ti_dotted(const char *name, size_t len) {
    char buf[256];
    size_t dots = sizeof TI_DOTS - 1;
    if (len + dots > sizeof buf) return NULL;
    if (ti_width(name, len) > TI_LONG) {
        memcpy(buf, &TI_DOTS[1], dots - 1);
        buf[dots - 1] = ' ';
        memcpy(buf + dots, name, len);
    } else {
        memcpy(buf, name, len);
        memcpy(buf + len, TI_DOTS, dots);
    }
    return ti_arc_of(buf, len + dots);
}

// The first TI_SHORT characters and "…" (UTF-8). 0 for a shorter name.
static size_t ti_cut(char out[4 * TI_SHORT + 4], const char *text, size_t len) {
    size_t n = 0, chars = 0;
    for (; n < len; n++)
        if ((text[n] & 0xc0) != 0x80 && chars++ == TI_SHORT) break;
    if (n == len || n > 4 * TI_SHORT) return 0;
    memcpy(out, text, n);
    memcpy(out + n, "\xe2\x80\xa6", 3);
    return n + 3;
}

// The same for a SharedString: its first byte is the length of a short text that follows, or says
// that a pointer (+ 8) and a length (+ 0x10) do. The one written is ours, so nothing needs to
// release it. Returns how much of the row the name and the dots need, 0 without dots.
static float ti_dot_name(uint8_t *name, int dots, int faces) {
    size_t len = name[0];
    const char *text = (const char *)name + 1;
    if (len > TI_SHARED) return 0;
    if (len >= TI_STATIC) {
        text = *(const char *const *)(name + 8) + (len == TI_SHARED ? 16 : 0);
        len = *(const size_t *)(name + 0x10);
    }
    char fit[4 * TI_SHORT + 4];
    if (faces && len < 256) {
        size_t n = ti_cut(fit, text, len);
        if (n) text = fit, len = n;
    }
    uint64_t *arc = dots ? ti_dotted(text, len) : text == fit ? ti_arc_of(text, len)
                                                              : NULL;
    float wide = dots ? TI_NAME_LEFT + ti_width(text, len) + TI_DOTS_WIDE : 0;
    if (!arc) return wide;
    name[0] = TI_SHARED;
    *(uint64_t **)(name + 8) = arc;
    *(size_t *)(name + 0x10) = len + (dots ? sizeof TI_DOTS - 1 : 0);
    return wide;
}

static __attribute__((used)) void *ti_label(void *out, void *builder, uint64_t *arc, size_t len) {
    if ((uintptr_t)__builtin_return_address(0) != ti_name_site || !ti_channel)
        return CALL_OUT(ti_orig_label, out, builder, arc, len);
    const char *who = ti_typing(ti_channel);
    if (ti_cx) {
        struct ti_row *r = ti_row(ti_channel);
        *r = (struct ti_row){ti_channel, ti_channel, ti_cx[0], ((uint32_t *)ti_cx)[2], ((uint32_t *)ti_cx)[3],
            ti_look(who), 0};
    }
    uint64_t *ours = who && arc ? ti_dotted((const char *)(arc + 2), len) : NULL;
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

// Over the row, left of the buttons it has when you point at it. `wide` is what the name and the
// dots need: a list that's too narrow for the pictures too has the dots alone.
static void *ti_add_faces(void *node, const char *urls, float wide) {
    void *over = pic_faces(urls, 3, TI_FACE);
    if (wide > 0) {
        // With no room, the pictures wrap to a second line below the row, which is hidden, as the
        // empty box in the first line is as high as the row.
        void *line = NEW();
        cr_put(cr_node_style(&line), BX_SIZE + 8, 2, 1);
        line = ADD_FIXED(ROW(NEW()), DO(FLEX_1, line));
        over = DO(OVERFLOW_HIDDEN, DO(FLEX_WRAP, DO(ITEMS_CENTER, ADD_FIXED(line, over))));
    }
    uint8_t *s = cr_node_style(&over);
    s[CR_S_POSITION] = 1;
    cr_put(s, CR_S_INSET, 0, 0);
    cr_put(s, CR_S_INSET + 8, 0, ZOOMED(TI_FACES_RIGHT));
    cr_put(s, CR_S_INSET + 16, 0, 0);
    if (wide > 0) cr_put(s, CR_S_INSET + 24, 0, ZOOMED(wide));
    return ADD_FIXED(node, over);
}

static const char *ti_faces(const char *who) {
    const char *space = who ? strchr(who, ' ') : NULL;
    return space && ti_can_draw ? space + 1 : NULL;
}

// TI_ROW only reads the row, so a copy with another name does, and it returns the row's node, which
// the pictures go in.
static __attribute__((used)) void *ti_text_row(const uint8_t *row, void *a, void *b, void *c, void *d, void *e,
    void *f) {
    uint64_t channel = *(const uint64_t *)(row + TI_ROW_ID);
    const char *who = ti_typing(channel), *faces = ti_faces(who);
    if (ti_revs && ti_item < ti_revs->count) {
        uint64_t key = ti_revs->rows[ti_item].key;
        *ti_row(key) = (struct ti_row){key, channel, ti_list_app, ti_list_id[0], ti_list_id[1], ti_look(who), 0};
    }
    uint64_t copy[TI_ROW_SIZE / 8];
    float wide = 0;
    if (who) {
        memcpy(copy, row, sizeof copy);
        wide = ti_dot_name((uint8_t *)copy + TI_ROW_NAME, *who != '0' || !faces, faces != NULL);
        row = (const uint8_t *)copy;
    }
    void *node = ti_orig_row(row, a, b, c, d, e, f);
    return node && faces ? ti_add_faces(node, faces, wide) : node;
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
    if (!revs || !ti_nstale || !revs->count) return revs;
    // each list once after a change: a stale row can be in a server that isn't open
    static uint64_t was[4];
    const uint64_t now[4] = {ti_changes, (uint64_t)(uintptr_t)revs->rows, revs->count, revs->rows[0].key};
    if (!memcmp(was, now, sizeof was)) return revs;
    memcpy(was, now, sizeof was);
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

// While the file stays the same, looking at it is all this does.
static void ti_tick(void) {
    static uint64_t seen;
    static int was_on;
    int is_on = native_on(TI_NAME);
    if (!ti_table || (!is_on && !was_on)) return;
    if (!cr_news(ti_table, &seen) && is_on == was_on) return;
    was_on = is_on;
    ti_nstale = 0;
    for (size_t i = 0; i < TI_ROWS; i++) {
        struct ti_row *r = &ti_rows[i];
        if (!r->id) continue;
        uint32_t want = ti_look(ti_typing(r->channel));
        if (want != r->look) r->stale = r->id != r->channel;
        ti_nstale += r->stale;
        if (want == r->look) continue;
        r->look = want;
        if (rd_notify && r->app) rd_notify(r->app, r->lo, r->hi);
    }
    ti_changes++;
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
    if (b->fn[TI_STYLE].addr) cr_styles(b, TI_STYLE);
    ti_can_draw = cr_node_style && pic_can() && fits(B, FLEX_1) && fits(B, FLEX_WRAP) && fits(B, OVERFLOW_HIDDEN);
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
