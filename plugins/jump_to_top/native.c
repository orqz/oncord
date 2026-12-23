// SPDX-License-Identifier: GPL-3.0-or-later
// JumpToTop's button at the top of a channel, before the pins: jumps to the channel's first message.

#include "native.addr.h"
#include "../../preload/native/view.h"

// The pins button's props hold its click handler, an Rc of a closure with the workspace's handle.
#define JT_P_CLICK 0x38
#define JT_SCAN 0x80            // how much of the closure to look through

typedef void *(*jt_pins_fn)(void *out, uint8_t *props, void *window, void *app);
typedef void (*jt_jump_fn)(void *workspace, uint64_t channel, uint64_t message, int, void *window, void **cx);
static jt_pins_fn jt_orig;
static struct view_rows jt_rows = {NULL, JT_UPGRADE, JT_DROP, JT_UPDATE};

// Each window's workspace, with our button's click handler: an Rc that is never freed
#define JT_WINDOWS 4
static struct jt_window {
    struct cb_rc rc;            // rc.which: its place here
    uint8_t workspace[CP_HANDLE] __attribute__((aligned(8)));
} jt_windows[JT_WINDOWS];
static struct jt_window *jt_window(const uint8_t *workspace) {
    static unsigned next;
    for (int i = 0; i < JT_WINDOWS; i++)
        if (!memcmp(jt_windows[i].workspace, workspace, CP_HANDLE)) return &jt_windows[i];
    struct jt_window *w = &jt_windows[next++ % JT_WINDOWS];
    memcpy(w->workspace, workspace, CP_HANDLE);
    return w;
}

// Finds the workspace's handle in the pins' click handler. NULL if it isn't there.
static struct jt_window *jt_find(const uint8_t *props) {
    const uint8_t *type = NATIVE_DATA(jt_rows.b, JT_TYPE), *rc;
    uint64_t c[JT_SCAN / 8];
    memcpy(&rc, props + JT_P_CLICK, 8);
    if (!rc || !mem_read(c, rc, sizeof c)) return NULL;
    for (size_t i = 2; i + 4 <= JT_SCAN / 8; i++)
        if (!memcmp(c + i + 2, type, 16) && cp_handle_ok((uint8_t *)(c + i)))
            return jt_window((uint8_t *)(c + i));
    return NULL;
}

// The open channel's id, or 0: what fn(workspace, app) -> Option<u64> returns, in two registers.
#if NATIVE_WINDOWS
__asm__(
    ".text\n"
    ".p2align 4\n"
    ".seh_proc oncord_jt_channel\n"
    "oncord_jt_channel:\n"           // (fn: rcx, workspace: rdx, app: r8); C has no name for rdx
    "    sub $0x28, %rsp\n"
    "    .seh_stackalloc 0x28\n"
    "    .seh_endprologue\n"
    "    mov %rcx, %rax\n"
    "    mov %rdx, %rcx\n"
    "    mov %r8, %rdx\n"
    "    call *%rax\n"
    "    xor %ecx, %ecx\n"
    "    cmp $1, %rax\n"
    "    mov %rdx, %rax\n"
    "    cmovne %rcx, %rax\n"
    "    add $0x28, %rsp\n"
    "    ret\n"
    ".seh_endproc\n");
uint64_t oncord_jt_channel(void *fn, void *workspace, void *app);
#define jt_channel oncord_jt_channel
#else
struct jt_option {
    uint64_t some, id;
};
typedef struct jt_option (*jt_channel_fn)(void *workspace, void *app);
static uint64_t jt_channel(void *fn, void *workspace, void *app) {
    struct jt_option o = ((jt_channel_fn)fn)(workspace, app);
    return o.some == 1 ? o.id : 0;
}
#endif

static void jt_go(void *window, uint8_t *workspace, void **cx) {
    uint64_t channel = jt_channel(NATIVE_AT(jt_rows.b, JT_CHANNEL), workspace, cx[0]);
    // nothing in a channel is older than its own id, so Phoenix loads what comes after it
    if (channel) ((jt_jump_fn)NATIVE_AT(jt_rows.b, JT_JUMP))(workspace, channel, channel, 1, window, cx);
}
static void jt_clicked(uint64_t *which, void *event, void *window, void *app) {
    (void)event;
    if (!view_update(&jt_rows, app, jt_windows[*which % JT_WINDOWS].workspace, NATIVE_DATA(jt_rows.b, JT_TYPE),
            (const char *)NATIVE_DATA(jt_rows.b, JT_NAME), JT_NAME_LEN, jt_go, window))
        LOG("JumpToTop: the window is gone\n");
}
static void *jt_vtable[6];      // drop (none), size, align, call_once, call_mut, call

static void *jt_pins(void *out, uint8_t *props, void *window, void *app) {
    struct jt_window *w = native_on("JumpToTop") ? jt_find(props) : NULL;
    void *r = CALL_OUT(jt_orig, out, props, window, app);
    if (!w) return r;
    static const struct chat_button look = {"ArrowLargeUp", "Jump to Top", 0, 0};
    buf row;
    uint8_t any[32] __attribute__((aligned(16)));
    cr_put(*(uint8_t **)(cb_div(row) + CB_INTER_STYLE), CR_S_GAP, 0, CB_GAP * ((rem_fn)at(REM))(1));
    cb_button(any, "oncord-jump-to-top", &look, &w->rc, jt_vtable, theme_style(app), app);
    ((push_fn)at(CHILDREN_PUSH))(row + CB_DIV_CHILDREN, any);
    memcpy(any, out, sizeof any);
    ((push_fn)at(CHILDREN_PUSH))(row + CB_DIV_CHILDREN, any);
    CALL_OUT((into_any_fn)at(DIV_INTO_ANY), out, row);
    return r;
}

#if NATIVE_MAC
// arm64: `out` comes in x8; the stub makes it the first argument
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_jt_pins_thunk\n"
    "_oncord_jt_pins_thunk:\n"
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_jt_pins\n");
void oncord_jt_pins_thunk(void);
__attribute__((used, visibility("hidden"))) void *oncord_jt_pins(void *out, uint8_t *props, void *window, void *app) {
    return jt_pins(out, props, window, app);
}
#define JT_DETOUR ((void *)oncord_jt_pins_thunk)
#else
#define JT_DETOUR ((void *)jt_pins)
#endif

static void jt_install(const struct native_build *b) {
    jt_rows.b = b;
    jt_vtable[1] = jt_vtable[2] = (void *)8;
    jt_vtable[3] = jt_vtable[4] = jt_vtable[5] = RAW(jt_clicked);
    for (int i = 0; i < JT_WINDOWS; i++) jt_windows[i].rc = (struct cb_rc){1ull << 32, 1, (uint64_t)i};
    if (!cb_builders(b, JT_NEW, JT_INTO_ANY, JT_TIP)) jt_orig = (jt_pins_fn)native_hook(b, JT_PINS, JT_DETOUR);
    LOG("JumpToTop: %s\n", jt_orig ? "a button at the top of a channel" : "no button at the top of a channel");
}

NATIVE_PLUGIN(jump_to_top, "JumpToTop", JT_BUILDS, JT_NFN, JT_NDATA, jt_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&jump_to_top)
