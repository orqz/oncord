// SPDX-License-Identifier: GPL-3.0-or-later
// Replies to and edits chat messages for MessageClickActions and QuickReply, through the chat
// pane's own Reply and Edit commands. Nothing here sends anything.

// CP_DISPATCH  gpui's Window::dispatch_event(window, &PlatformInput, app): every mouse and key
//              event. Returns (propagate, default_prevented) in rax/rdx; (1, 0) for an event it
//              ignores.
// CP_DROP      PlatformInput's destructor (only key events own memory)
// CP_ROW       MessageRow's render(row, ...): the props, Rc<dyn Any> of CP_ROW_TYPE, at row+0x228;
//              the message id at props+0x58
// CP_TOOLBAR   the hover bar's builder(props, cx, u8), only for the row under the mouse: message id
//              at props+0x58, "Edit" shown at +0x65, "Reply" shown at +0x66
// CP_REPLY     and CP_EDIT: (&WeakEntity<ChatPaneView>, &&mut App, &u64 message, &mut Window) ->
//              Option<error>
// CP_ERR_DROP  drops that error
// CP_PANE_TYPE TypeId of ChatPaneView, 16 bytes

// A pane handle is {entity id u64, Weak<entity ref counts>, TypeId}, 32 bytes. We find one by
// searching the stack above the hover bar's builder; the nearest match is the pane drawing that
// row. A copy is safe to keep: the handlers upgrade the id and do nothing when the pane is gone.
#ifndef ONCORD_CHAT_PANE_H
#define ONCORD_CHAT_PANE_H

enum {
    CP_DISPATCH,
    CP_DROP,
    CP_ROW,
    CP_TOOLBAR,
    CP_REPLY,
    CP_EDIT,
    CP_ERR_DROP,
    CP_NFN
};
enum {
    CP_PANE_TYPE,
    CP_ROW_TYPE,
    CP_NDATA
};

// PlatformInput (gpui): a u32 tag, then the event.
#define CP_TAG_KEY_DOWN 7
#define CP_TAG_MOUSE_DOWN 10
#define CP_TAG_MOUSE_UP 11
#define CP_TAG_MOUSE_MOVE 13
#define CP_KEY_PTR 0x10          // KeyDown: keystroke.key as (cap, ptr, len) at +8
#define CP_KEY_LEN 0x18
#define CP_KEY_CTRL 0x38         // then control, alt, shift, platform
#define CP_KEY_ALT 0x39
#define CP_KEY_SHIFT 0x3a
#define CP_KEY_PLATFORM 0x3b
#define CP_KEY_HELD 0x40         // is_held: a repeat
#define CP_MOUSE_AT 0x8          // MouseDown, MouseUp: position (two f32), click_count, button, modifiers
#define CP_MOUSE_CLICKS 0x10
#define CP_MOUSE_END 0x20
#define CP_MOUSE_BUTTON 0x18
#define CP_MOUSE_CTRL 0x19
#define CP_MOUSE_SHIFT 0x1b
#define CP_MOUSE_PLATFORM 0x1c
// Cmd on macOS, Ctrl elsewhere (as Vencord's IS_MAC checks do).
#define CP_KEY_CMD (NATIVE_MAC ? CP_KEY_PLATFORM : CP_KEY_CTRL)
#define CP_KEY_NOT_CMD (NATIVE_MAC ? CP_KEY_CTRL : CP_KEY_PLATFORM)
#define CP_MOUSE_CMD (NATIVE_MAC ? CP_MOUSE_PLATFORM : CP_MOUSE_CTRL)
#define CP_LEFT 2                // MouseButton::Left (Navigate's two values come first)

#define CP_ROW_RC 0x228
#define CP_ROW_VT 0x230
#define CP_PROPS_ID 0x58
#define CP_PROPS_EDIT 0x65
#define CP_PROPS_REPLY 0x66

#define CP_HANDLE 32
#define CP_SCAN 0x20000          // how far up the stack to look for the pane handle

#if defined(_WIN32)
#define CP_ABI __attribute__((ms_abi))
#define CP_HIDDEN
#else
#define CP_ABI
#define CP_HIDDEN __attribute__((visibility("hidden")))
#endif

typedef void *(CP_ABI *cp_handler_fn)(const uint8_t *pane, void *const *app, const uint64_t *message, void *window);
typedef void(CP_ABI *cp_drop_fn)(void *p);
typedef void(CP_ABI *cp_type_fn)(uint8_t out[16], const void *self);

// Calls a Rust `type_id(&self)` from a vtable. The 16 bytes come back through a pointer in the
// first argument on x86-64 and through x8 on arm64, which C uses only for structs over 16 bytes.
#if NATIVE_MAC
struct cp_tid_ret {
    uint8_t b[24];
};
typedef struct cp_tid_ret (*cp_type_ret_fn)(const void *self);
static void cp_type_of(uintptr_t fn, uint8_t out[16], const void *self) {
    struct cp_tid_ret r = ((cp_type_ret_fn)CODE(fn))(self);
    memcpy(out, r.b, 16);
}
#else
static void cp_type_of(uintptr_t fn, uint8_t out[16], const void *self) {
    ((cp_type_fn)CODE(fn))(out, self);
}
#endif
typedef void *(*cp_fwd_fn)(void *, void *, void *, void *, void *, void *, void *, void *, void *, void *,
    void *, void *, void *, void *);
#define CP_PARAMS void *a0, void *a1, void *a2, void *a3, void *a4, void *a5, void *a6, void *a7, \
                  void *a8, void *a9, void *a10, void *a11, void *a12, void *a13
#define CP_PASS a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, a12, a13

// Gets each event before Phoenix; return CP_TAKE to take it (Phoenix never sees it), or CP_SWALLOW so that
// a key doesn't write its letter either.
enum {
    CP_TAKE = 1,
    CP_SWALLOW
};
typedef int (*cp_event_cb)(void *window, uint8_t *event, void *app);
#define CP_MAX_CBS 16
static cp_event_cb cp_cbs[CP_MAX_CBS];
static size_t cp_ncbs;

static const struct native_build *cp_b;   // the build entry whose hooks went in
static int cp_failed;
static cp_fwd_fn cp_orig_row, cp_orig_toolbar;
CP_HIDDEN void *oncord_cp_orig_dispatch;

// The message under the mouse (its hover bar is drawn), or 0.
static uint64_t cp_hover;
static uint8_t cp_hover_edit, cp_hover_reply;
// The row MessageRow is drawing now, and whether its hover bar was built.
static uint64_t cp_row;
static int cp_row_bar;
// The chat pane's handle, once found.
static uint8_t cp_pane[CP_HANDLE];
static int cp_have_pane;
// Told after a message's row was built, with its buttons (QuickReply).
typedef void (*cp_row_cb)(uint64_t id, int edit, int reply);
static cp_row_cb cp_on_row;
// The messages drawn lately whose hover bar has neither Reply nor Edit: you can't write in their channel.
#define CP_SHUT 256
static uint64_t cp_shut[CP_SHUT];
// Told when the pane's handle was found, while cp_row (or 0) is drawn.
static void (*cp_on_pane)(void);
static long long cp_last_row, cp_last_scan;   // when a row was drawn / the stack searched

// Messages

static int cp_shut_at(uint64_t message) {
    for (int i = 0; message && i < CP_SHUT; i++)
        if (cp_shut[i] == message) return i;
    return -1;
}
static int cp_is_shut(uint64_t message) { return cp_shut_at(message) >= 0; }
static void cp_note_shut(uint64_t message, int shut) {
    static size_t next;
    int i = cp_shut_at(message);
    if (shut && i < 0) cp_shut[next++ % CP_SHUT] = message;
    if (!shut && i >= 0) cp_shut[i] = 0;
}

// A row's props (MessageRow's own input), or NULL if it holds something else.
static const uint8_t *cp_row_props(const uint8_t *row) {
    const uint8_t *rc;
    const uintptr_t *vt;
    if (!row || !mem_read(&rc, row + CP_ROW_RC, sizeof rc) || !rc) return NULL;
    if (!mem_read(&vt, row + CP_ROW_VT, sizeof vt) || !vt) return NULL;
    uintptr_t v[4];   // drop, size, align, type_id
    if (!mem_read(v, vt, sizeof v) || !v[2] || (v[2] & (v[2] - 1)) || v[2] > 4096 || !v[3]) return NULL;
    const uint8_t *data = rc + ((v[2] - 1) & ~(uintptr_t)15) + 16;
    uint8_t type[16];
    cp_type_of(v[3], type, data);
    if (memcmp(type, NATIVE_DATA(cp_b, CP_ROW_TYPE), 16)) return NULL;
    return data;
}

// The pane handle

// Is this a live entity handle? Its Weak must point at a ref-count block (strong and weak counts,
// then the slots' length) that covers the id's slot.
static int cp_handle_ok(const uint8_t *h) {
    uint64_t id, weak;
    memcpy(&id, h, 8);
    memcpy(&weak, h + 8, 8);
    if (!id || !weak || weak == ~(uint64_t)0 || (weak & 7)) return 0;
    uint64_t c[6];
    if (!mem_read(c, (const void *)(uintptr_t)weak, sizeof c)) return 0;
    uint32_t slot = (uint32_t)(id >> 32);
    return c[0] >= 1 && c[0] < (1ull << 40) && c[1] >= 1 && c[1] < (1ull << 40) && c[4] && c[5] > slot &&
        c[5] < (1ull << 28);
}

// Searches the stack from this frame up for the pane handle.
static __attribute__((noinline)) int cp_find_pane(void) {
    const uint8_t *type = NATIVE_DATA(cp_b, CP_PANE_TYPE);
    uintptr_t sp = (uintptr_t)__builtin_frame_address(0) & ~(uintptr_t)7;
    uint8_t buf[512];
    for (size_t off = 0; off < CP_SCAN; off += sizeof buf - CP_HANDLE) {
        if (!mem_read(buf, (const void *)(sp + off), sizeof buf)) break;
        for (size_t i = 16; i + 16 <= sizeof buf; i += 8)
            if (!memcmp(buf + i, type, 16) && cp_handle_ok(buf + i - 16)) {
                if (!cp_have_pane) LOG("chat pane: found its handle %#zx above the hover bar\n", off + i - 16);
                memcpy(cp_pane, buf + i - 16, CP_HANDLE);
                cp_have_pane = 1;
                if (cp_on_pane) cp_on_pane();
                return 1;
            }
    }
    return 0;
}

// Commands

enum {
    CP_CMD_REPLY,
    CP_CMD_EDIT
};

// Runs Reply or Edit on `message` in the chat pane. 1 if it ran.
static int cp_run(int cmd, uint64_t message, void *window, void *app) {
    if (!cp_b || !cp_have_pane || !message || !window || !app) return 0;
    if (!cp_handle_ok(cp_pane)) {
        cp_have_pane = 0;
        return 0;
    }
    void *const cx = app;
    cp_handler_fn h = (cp_handler_fn)NATIVE_AT(cp_b, cmd == CP_CMD_EDIT ? CP_EDIT : CP_REPLY);
    void *err = h(cp_pane, &cx, &message, window);
    if (err) {
        LOG("chat pane: %s on %llu didn't run (the pane is gone)\n", cmd == CP_CMD_EDIT ? "edit" : "reply",
            (unsigned long long)message);
        ((cp_drop_fn)NATIVE_AT(cp_b, CP_ERR_DROP))(&err);
        cp_have_pane = 0;
        return 0;
    }
    return 1;
}

// Popovers

// Closes an open popover (a small profile), as a click beside it does: it would be drawn above a dialog.
// The click is the last real one, moved to the window's corner. It's given to Phoenix before the next move
// of the mouse, which then puts the mouse back in its place. Call it only while something of ours covers the
// whole window, so that the click can't reach what's there; with NULL when that goes. Leave a click alone
// while cp_not_real is set.
static uint8_t cp_last_click[CP_MOUSE_END];
static int cp_not_real;
static void *cp_covered;   // the window to do it in
static void cp_close_popovers(void *window) { cp_covered = window; }

static void cp_popovers(void *window, const uint8_t *event, void *app) {
    static uint8_t click[0x100] __attribute__((aligned(16)));   // more than a PlatformInput; nothing in a click is owned
    uint32_t tag;
    memcpy(&tag, event, sizeof tag);
    if (tag == CP_TAG_MOUSE_DOWN) memcpy(cp_last_click, event, sizeof cp_last_click);
    cp_not_real = 0;
    if (!cp_covered || cp_covered != window || tag != CP_TAG_MOUSE_MOVE || !*(uint32_t *)(void *)cp_last_click) return;
    cp_covered = NULL;
    static const float corner[2] = {30, 60};
    cp_not_real = 1;   // until the next event: what a click starts may run after this one
    for (tag = CP_TAG_MOUSE_DOWN; tag <= CP_TAG_MOUSE_UP; tag++) {
        memset(click, 0, sizeof click);
        memcpy(click, cp_last_click, sizeof cp_last_click);
        memcpy(click, &tag, sizeof tag);
        memcpy(click + CP_MOUSE_AT, corner, sizeof corner);
        click[CP_MOUSE_BUTTON] = CP_LEFT;
        ((void (*)(void *, void *, void *))oncord_cp_orig_dispatch)(window, click, app);
    }
}

// Hooks

// After a click on one of our buttons in the chat. Messages can move because of it (HideMedia), so the
// second half of a double click would hit whatever is there then, like a reaction. The same when a window of
// ours has closed since the first half, or opened: a click beside it closes it.
#define CP_DOUBLE_MS 500
static long long cp_clicked_ours = -CP_DOUBLE_MS;
static int (*cp_window)(void);   // dialog.h's: which window of ours is open, 0 for none

static int cp_second_half(const uint8_t *event, long long now) {
    uint32_t tag;
    uint64_t clicks;
    memcpy(&tag, event, 4);
    if (tag != CP_TAG_MOUSE_DOWN || event[CP_MOUSE_BUTTON] != CP_LEFT) return 0;
    memcpy(&clicks, event + CP_MOUSE_CLICKS, 8);   // Phoenix counts: 1 if it's elsewhere or later
    static int first;                              // the window at the first of these clicks
    int open = cp_window ? cp_window() : 0;
    if (clicks <= 1) first = open;
    else if (open != first) return 1;
    return clicks > 1 && now - cp_clicked_ours < CP_DOUBLE_MS;
}

// Called from the dispatch stub; CP_TAKE or CP_SWALLOW takes the event.
CP_HIDDEN __attribute__((used, noinline)) int oncord_cp_event(void *window, uint8_t *event, void *app) {
    if (!event) return 0;
    if (cp_second_half(event, oncord_now_ms())) {   // (a mouse event owns no memory)
        LOG("chat pane: the second half of a double click, ignored\n");
        return CP_TAKE;
    }
    cp_popovers(window, event, app);
    for (size_t i = 0; i < cp_ncbs; i++) {
        int took = cp_cbs[i](window, event, app);
        if (!took) continue;
        // Phoenix drops an event when it's done, so one we take has to be dropped here
        ((cp_drop_fn)NATIVE_AT(cp_b, CP_DROP))(event);
        return took;
    }
    return 0;
}

#if defined(__x86_64__) && (NATIVE_LINUX || NATIVE_WINDOWS)
// The detour on CP_DISPATCH: returns (1, 0) in eax/edx if oncord_cp_event took the event, (0, 1) if it
// swallowed it, else runs Phoenix's own
#if NATIVE_WINDOWS
__asm__(
    ".text\n"
    ".p2align 4\n"
    "oncord_cp_dispatch_stub:\n"     // (window: rcx, event: rdx, app: r8)
    "    push %rcx\n"
    "    push %rdx\n"
    "    push %r8\n"
    "    push %r9\n"
    "    sub $0x28, %rsp\n"
    "    call oncord_cp_event\n"
    "    add $0x28, %rsp\n"
    "    pop %r9\n"
    "    pop %r8\n"
    "    pop %rdx\n"
    "    pop %rcx\n"
    "    test %eax, %eax\n"
    "    jnz 1f\n"
    "    jmp *oncord_cp_orig_dispatch(%rip)\n"
    "1:  lea -1(%rax), %edx\n"
    "    mov $1, %eax\n"
    "    sub %edx, %eax\n"
    "    ret\n");
#else
__asm__(
    ".text\n"
    ".p2align 4\n"
    ".hidden oncord_cp_dispatch_stub\n"
    "oncord_cp_dispatch_stub:\n"     // (window: rdi, event: rsi, app: rdx)
    "    push %rdi\n"
    "    push %rsi\n"
    "    push %rdx\n"
    "    push %rcx\n"
    "    push %r8\n"
    "    push %r9\n"
    "    sub $8, %rsp\n"
    "    call oncord_cp_event\n"
    "    add $8, %rsp\n"
    "    pop %r9\n"
    "    pop %r8\n"
    "    pop %rcx\n"
    "    pop %rdx\n"
    "    pop %rsi\n"
    "    pop %rdi\n"
    "    test %eax, %eax\n"
    "    jnz 1f\n"
    "    jmp *oncord_cp_orig_dispatch(%rip)\n"
    "1:  lea -1(%rax), %edx\n"
    "    mov $1, %eax\n"
    "    sub %edx, %eax\n"
    "    ret\n");
#endif
void oncord_cp_dispatch_stub(void);
#define CP_STUB ((void *)oncord_cp_dispatch_stub)
#define CP_HAVE_STUB 1
#elif NATIVE_MAC
// arm64: the two bytes come back in w0 and w1. Every argument register and x8 is kept for Phoenix's
// function. The trampoline is a signed pointer on arm64e (CODE), hence braaz.
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_cp_dispatch_stub\n"
    "_oncord_cp_dispatch_stub:\n"
    "    .cfi_startproc\n"
    "    stp x29, x30, [sp, #-0x60]!\n"
    "    mov x29, sp\n"
    "    .cfi_def_cfa w29, 0x60\n"
    "    .cfi_offset w30, -0x58\n"
    "    .cfi_offset w29, -0x60\n"
    "    stp x0, x1, [sp, #0x10]\n"
    "    stp x2, x3, [sp, #0x20]\n"
    "    stp x4, x5, [sp, #0x30]\n"
    "    stp x6, x7, [sp, #0x40]\n"
    "    str x8, [sp, #0x50]\n"
    "    bl _oncord_cp_event\n"
    "    mov w9, w0\n"
    "    ldp x0, x1, [sp, #0x10]\n"
    "    ldp x2, x3, [sp, #0x20]\n"
    "    ldp x4, x5, [sp, #0x30]\n"
    "    ldp x6, x7, [sp, #0x40]\n"
    "    ldr x8, [sp, #0x50]\n"
    "    ldp x29, x30, [sp], #0x60\n"
    "    cbnz w9, 1f\n"
    "    adrp x16, _oncord_cp_orig_dispatch@PAGE\n"
    "    ldr x16, [x16, _oncord_cp_orig_dispatch@PAGEOFF]\n"
#if defined(__arm64e__)
    "    braaz x16\n"
#else
    "    br x16\n"
#endif
    "1:  sub w1, w9, #1\n"
    "    eor w0, w1, #1\n"
    "    ret\n"
    "    .cfi_endproc\n");
void oncord_cp_dispatch_stub(void);
#define CP_STUB ((void *)oncord_cp_dispatch_stub)
#define CP_HAVE_STUB 1
#else
#define CP_STUB NULL
#define CP_HAVE_STUB 0
#endif

static void *CP_ABI cp_row_hook(CP_PARAMS) {
    const uint8_t *props = cp_row_props(a0);
    uint64_t id = 0;
    if (props) mem_read(&id, props + CP_PROPS_ID, sizeof id);
    uint64_t outer = cp_row;
    int outer_bar = cp_row_bar;
    cp_row = id;
    cp_row_bar = 0;
    if (id) {
        uint8_t may[2];
        if (mem_read(may, props + CP_PROPS_EDIT, 2)) cp_note_shut(id, !may[0] && !may[1]);
        cp_last_row = oncord_now_ms();
        // look for the pane's handle here too, at most once a second: QuickReply needs it before
        // any hover
        if (cp_last_row - cp_last_scan > (cp_have_pane ? 1000 : 250)) {
            cp_last_scan = cp_last_row;
            cp_find_pane();
        }
    }
    void *r = cp_orig_row(CP_PASS);
    if (id && !cp_row_bar && cp_hover == id) cp_hover = 0;   // redrawn without its hover bar
    if (id && props && cp_on_row) {
        uint8_t f[2];
        if (mem_read(f, props + CP_PROPS_EDIT, 2)) cp_on_row(id, f[0] != 0, f[1] != 0);
    }
    cp_row = outer;
    cp_row_bar = outer_bar;
    return r;
}

static void *CP_ABI cp_toolbar_hook(CP_PARAMS) {
    const uint8_t *props = a0;
    uint64_t id = 0;
    uint8_t f[2] = {0, 0};
    if (props && mem_read(&id, props + CP_PROPS_ID, sizeof id) && id && mem_read(f, props + CP_PROPS_EDIT, 2)) {
        cp_hover = id;
        cp_hover_edit = f[0] != 0;
        cp_hover_reply = f[1] != 0;
        if (cp_row == id) cp_row_bar = 1;
        long long now = oncord_now_ms();
        if (now - cp_last_scan > 100) {   // the bar is built each frame while hovered
            cp_last_scan = now;
            cp_find_pane();
        }
    }
    return cp_orig_toolbar(CP_PASS);
}

// Installs the hooks once and adds `cb`. 0 when the hooks are in.
static int cp_install(const struct native_build *b, cp_event_cb cb) {
    if (cp_failed) return -1;
    if (!cp_b) {
        if (!CP_HAVE_STUB) return -1;
        cp_b = b;
        cp_orig_row = native_hook(b, CP_ROW, (void *)cp_row_hook);
        cp_orig_toolbar = native_hook(b, CP_TOOLBAR, (void *)cp_toolbar_hook);
        oncord_cp_orig_dispatch = native_hook(b, CP_DISPATCH, CP_STUB);
        if (!cp_orig_row || !cp_orig_toolbar || !oncord_cp_orig_dispatch) {
            LOG("chat pane: couldn't hook (row %p, hover bar %p, events %p)\n", (void *)cp_orig_row,
                (void *)cp_orig_toolbar, oncord_cp_orig_dispatch);
            cp_failed = 1;   // hooks already in only keep notes; nothing acts
            return -1;
        }
    }
    if (cp_ncbs == CP_MAX_CBS) return -1;
    cp_cbs[cp_ncbs++] = cb;
    return 0;
}

#endif
