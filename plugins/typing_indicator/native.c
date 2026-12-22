// SPDX-License-Identifier: GPL-3.0-or-later

#include "../../preload/native/chat_rows.h"
#include "../../preload/native/redraw.h"
#include "native.addr.h"

#define TI_NAME "TypingIndicator"
#define TI_FILE "native-typing-indicator.txt"
#define TI_DOTS " \xe2\x80\xa2\xe2\x80\xa2\xe2\x80\xa2"   // " •••" (UTF-8)
#define TI_ROWS 1024                    // rows remembered (power of two)
#define TI_ARCS 4096                    // names made, at most (each kept for good)
#define TI_FOREVER (1ull << 62)         // our Arcs' count: never released to 0

typedef void *(*ti_render_fn)(void *out, void *row, void *window, void **cx);
typedef void *(*ti_build_fn)(void *out, const uint8_t *props, void *window, void *cx);
typedef void *(*ti_label_fn)(void *out, void *builder, uint64_t *arc, size_t len);

static ti_render_fn ti_orig_render;
static ti_build_fn ti_orig_build;
static ti_label_fn ti_orig_label;
static uintptr_t ti_name_site;
static struct cr_table *ti_table;

static void **ti_cx;
static uint64_t ti_channel;

struct ti_row {
    uint64_t channel;
    void *app;
    uint32_t lo, hi;
    uint8_t dots;
};
static struct ti_row ti_rows[TI_ROWS];

static size_t ti_slot(uint64_t id) { return (size_t)((id * 0x9e3779b97f4a7c15ull) >> 23) & (TI_ROWS - 1); }

static struct ti_row *ti_row(uint64_t channel) {
    size_t i = ti_slot(channel);
    for (int k = 0; k < 8; k++, i = (i + 1) & (TI_ROWS - 1))
        if (ti_rows[i].channel == channel || !ti_rows[i].channel) return &ti_rows[i];
    return &ti_rows[ti_slot(channel)];
}

static int ti_typing(uint64_t channel) {
    struct cr_table *t = ti_table;
    if (!t || !t->slots || !channel) return 0;
    for (size_t i = cr_slot(channel, t->mask); t->slots[i].id; i = (i + 1) & t->mask)
        if (t->slots[i].id == channel) return 1;
    return 0;
}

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
static uint64_t *ti_dotted(const uint64_t *arc, size_t len) {
    char buf[256];
    size_t dots = sizeof TI_DOTS - 1;
    if (!arc || len + dots > sizeof buf) return NULL;
    memcpy(buf, arc + 2, len);
    memcpy(buf + len, TI_DOTS, dots);
    return ti_arc_of(buf, len + dots);
}

static __attribute__((used)) void *ti_label(void *out, void *builder, uint64_t *arc, size_t len) {
    if ((uintptr_t)__builtin_return_address(0) != ti_name_site || !ti_channel)
        return CALL_OUT(ti_orig_label, out, builder, arc, len);
    int dots = native_on(TI_NAME) && ti_typing(ti_channel);
    if (ti_cx) {
        struct ti_row *r = ti_row(ti_channel);
        *r = (struct ti_row){ti_channel, ti_cx[0], ((uint32_t *)ti_cx)[2], ((uint32_t *)ti_cx)[3], (uint8_t)dots};
    }
    uint64_t *ours = dots ? ti_dotted(arc, len) : NULL;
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
    for (size_t i = 0; i < TI_ROWS; i++) {
        struct ti_row *r = &ti_rows[i];
        if (!r->channel) continue;
        int want = live && ti_typing(r->channel);
        if (want == r->dots) continue;
        r->dots = (uint8_t)want;       // so it's asked for once; the draw sets it again
        if (rd_notify && r->app) rd_notify(r->app, r->lo, r->hi);
    }
}

#if NATIVE_MAC
#define TI_STUB(name, target) \
    __asm__(".text\n.p2align 2\n.private_extern _" #name "\n_" #name ":\n" \
            "    mov x3, x2\n    mov x2, x1\n    mov x1, x0\n    mov x0, x8\n    b _" #target "\n"); \
    void name(void)
TI_STUB(oncord_ti_label_stub, ti_label);
TI_STUB(oncord_ti_build_stub, ti_build);
TI_STUB(oncord_ti_render_stub, ti_render);
#define TI_D(name) ((void *)oncord_ti_##name##_stub)
#else
#define TI_D(name) ((void *)ti_##name)
#endif

static void ti_install(const struct native_build *b) {
    if (!b->fn[TI_LABEL].addr || !b->data[TI_NAME_SITE].addr) return;
    ti_table = cr_table(TI_FILE);
    ti_name_site = base + b->data[TI_NAME_SITE].addr + b->data[TI_NAME_SITE].len;
    ti_orig_label = (ti_label_fn)native_hook(b, TI_LABEL, TI_D(label));
    if (ti_orig_label) ti_orig_build = (ti_build_fn)native_hook(b, TI_BUILD, TI_D(build));
    if (ti_orig_build) ti_orig_render = (ti_render_fn)native_hook(b, TI_RENDER, TI_D(render));
    if (!ti_orig_render) {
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
