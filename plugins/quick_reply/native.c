// SPDX-License-Identifier: GPL-3.0-or-later
// QuickReply: Ctrl+Up/Down (Cmd on macOS) moves a reply up and down the messages on screen, with
// Shift it edits your own; Ctrl+Down past the newest closes the reply.

// Phoenix draws a row again only when it changed, but places every row in view each time the list
// is laid out (QR_PLACE): that is what's on screen, see qr_shown. A row that changed by itself is
// placed alone, from QR_ALONE, which says nothing about the others. Ids grow with time, so "above"
// is the next smaller id.

// Closing runs the listener of the reply bar's X (QR_LISTEN with QR_CANCEL), which needs neither
// the event nor the window. The walk starts from the newest again after Escape, Enter or QR_IDLE,
// and when going from replying to editing or back.

#include "native.addr.h"

#define QR_NAME "QuickReply"
#define QR_ROWS 512              // rows remembered, on screen or not
#define QR_LISTS 8               // message lists remembered (chat, thread, ...)
#define QR_STACK 0x2e30          // in the window: the views being drawn, Vec<entity id> (QR_VIEW reads it)
#define QR_IDLE 30000            // ms without a step: start from the newest again

// A row of a message list: a gpui view (its entity) that shows one message.
struct qr_row {
    uint64_t entity, id;
    float x;                     // its left edge in the window: which list it's in
    uint32_t last;               // when it was placed last (qr_clock), 0 never
    uint32_t drawn;              // qr_views when its message was drawn last
    uint8_t edit, reply;
};
static struct qr_row qr_rows[QR_ROWS];
static size_t qr_nrows;
static uint32_t qr_clock;        // counts rows placed
static uint32_t qr_views = 1;    // counts views placed
struct qr_list {
    float x;
    uint32_t frame;              // the last one that placed a row of it, 0: a free place
    uint32_t go;                 // qr_clock when that frame's first row was placed
};
static struct qr_list qr_lists[QR_LISTS];
static uint32_t qr_frame = 1;
static float qr_x;               // the list the pane's handle came from
static int qr_have_x;
// The view placed last. A message's row that is new or changed is drawn right after.
static struct {
    uint64_t entity;
    float x;
    int alone;
} qr_next;
static void *qr_window;
static uint64_t qr_target;      // the message the last step went to
static int qr_edit;             // that step was an edit
static long long qr_last;
static const struct native_build *qr_b;

// The pane's listener closure, as cx.listener() builds it: the pane's handle, then the handler
struct qr_listener {
    uint8_t pane[CP_HANDLE];
    uintptr_t fn;
};
typedef void(CP_ABI *qr_listen_fn)(const struct qr_listener *self, const void *event, void *window, void *app);

// Closes the reply bar, as its X button does. 1 if it ran.
static int qr_cancel(void *window, void *app) {
    if (!qr_b || !cp_have_pane || !app || !cp_handle_ok(cp_pane)) return 0;
    struct qr_listener l;
    memcpy(l.pane, cp_pane, CP_HANDLE);
    l.fn = (uintptr_t)RAW(NATIVE_AT(qr_b, QR_CANCEL));   // Phoenix calls it plainly
    ((qr_listen_fn)NATIVE_AT(qr_b, QR_LISTEN))(&l, NULL, window, app);
    return 1;
}

// The rows on screen

static int qr_same_x(float a, float b) { return a - b < 1 && b - a < 1; }

static struct qr_row *qr_find(uint64_t entity) {
    for (size_t i = 0; i < qr_nrows; i++)
        if (qr_rows[i].entity == entity) return &qr_rows[i];
    return NULL;
}

static struct qr_row *qr_add(uint64_t entity) {
    size_t at = 0;
    if (qr_nrows < QR_ROWS)
        at = qr_nrows++;
    else   // the one placed longest ago goes
        for (size_t i = 1; i < qr_nrows; i++)
            if (qr_rows[i].last < qr_rows[at].last) at = i;
    qr_rows[at] = (struct qr_row){.entity = entity};
    return &qr_rows[at];
}

static struct qr_list *qr_list_at(float x) {
    size_t at = 0;
    for (size_t i = 0; i < QR_LISTS; i++) {
        if (qr_lists[i].frame && qr_same_x(qr_lists[i].x, x)) return &qr_lists[i];
        if (qr_lists[i].frame < qr_lists[at].frame) at = i;
    }
    qr_lists[at] = (struct qr_list){.x = x};
    return &qr_lists[at];
}

// A list put this row at x. Lists place from the top or from the bottom, so only the frame says
// which rows belong together. `alone`: not the list did it.
static void qr_place(struct qr_row *r, float x, int alone) {
    if (!alone) {
        struct qr_list *l = qr_list_at(x);
        if (l->frame != qr_frame) l->go = qr_clock + 1;
        l->frame = qr_frame;
    }
    if (r->last && qr_have_x && qr_same_x(r->x, qr_x)) qr_x = x;   // the list moved sideways
    r->x = x;
    r->last = ++qr_clock;
}

// A message was drawn in this view. Rows drawn only to be measured aren't placed. A deleted message
// fades out inside the row above it, right after that row's own: only the first one counts.
static void qr_drawn(uint64_t entity, uint64_t id, int edit, int reply) {
    if (!entity) return;
    struct qr_row *r = qr_find(entity);
    if (!r) {
        r = qr_add(entity);
        if (qr_next.entity == entity) qr_place(r, qr_next.x, qr_next.alone);
    } else if (r->drawn == qr_views && r->id != id) {
        return;
    }
    r->drawn = qr_views;
    r->id = id;
    r->edit = edit != 0;
    r->reply = reply != 0;
}

// Does Phoenix still have this view? It lets a channel's rows go when it leaves the channel. The
// entities' counts are {count u64, generation u32}, 16 bytes each.
static int qr_alive(uint64_t entity) {
    uint64_t counts, c[6], slot[2];
    if (!cp_have_pane || !cp_handle_ok(cp_pane)) return 0;
    memcpy(&counts, cp_pane + 8, 8);
    if (!mem_read(c, (const void *)(uintptr_t)counts, sizeof c) || entity >> 32 >= c[5]) return 0;
    if (!mem_read(slot, (const void *)(uintptr_t)(c[4] + (entity >> 32) * 16), sizeof slot)) return 0;
    return (uint32_t)slot[1] == (uint32_t)entity && slot[0];
}

// On screen, in the list the pane belongs to? Not once that list was laid out without it.
static int qr_shown(const struct qr_row *r) {
    if (!r->last || !qr_have_x || !qr_same_x(r->x, qr_x) || r->last < qr_list_at(qr_x)->go) return 0;
    return qr_alive(r->entity);
}

// Can a step land on this row? The hover bar shows Edit in place of Reply on your own messages, so
// replies take either.
static int qr_can(const struct qr_row *r, int edit) {
    return edit ? r->edit : r->reply || r->edit;
}

static int qr_on_screen(uint64_t id) {
    for (size_t i = 0; i < qr_nrows; i++)
        if (id && qr_rows[i].id == id && qr_shown(&qr_rows[i])) return 1;
    return 0;
}

// The message to step to from `from` (0: none yet), up (older) or down. 0 when there's none.
static uint64_t qr_pick(uint64_t from, int up, int edit) {
    int from_shown = qr_on_screen(from);
    uint64_t best = 0;
    for (size_t i = 0; i < qr_nrows; i++) {
        const struct qr_row *r = &qr_rows[i];
        if (!qr_can(r, edit) || !qr_shown(r)) continue;
        if (!from_shown) {
            if (up && r->id > best) best = r->id;                       // the newest
        } else if (up ? r->id < from && r->id > best : r->id > from && (!best || r->id < best)) {
            best = r->id;
        }
    }
    return best;
}

// Has a step down from `from` gone past the newest message on screen? Then the reply is closed.
static int qr_past_newest(uint64_t from, int up, int edit) {
    return !up && !edit && qr_on_screen(from);
}

// Hooks

// The window's stack of views: capacity, pointer, length.
static int qr_stack(uint64_t *v) { return qr_window && mem_read(v, (const uint8_t *)qr_window + QR_STACK, 24); }

// The view being drawn, as Window::current_view() has it; 0 if it can't be read.
static uint64_t qr_view(void) {
    uint64_t v[3], entity = 0;
    if (!qr_stack(v)) return 0;
    if (!v[2] || v[2] > v[0] || v[0] > 4096) return 0;
    return mem_read(&entity, (const void *)(uintptr_t)(v[1] + 8 * (v[2] - 1)), 8) ? entity : 0;
}

static void qr_on_row(uint64_t id, int edit, int reply) {
    uint64_t entity = qr_view();
    qr_drawn(entity, id, edit, reply);
    const struct qr_row *r = qr_find(entity);
    if (r && r->last && (!qr_have_x || !qr_same_x(r->x, qr_x))) cp_last_scan = 0;   // another list: look whose it is
}

// The pane's handle was found above the row being drawn: that row's list is the pane's.
static void qr_on_pane(void) {
    uint64_t entity = qr_view();
    const struct qr_row *r = qr_find(entity);
    if (!entity || !(qr_next.entity == entity || (r && r->last))) return;
    qr_x = qr_next.entity == entity ? qr_next.x : r->x;
    qr_have_x = 1;
}

// Is this return address in the code that redraws one view inside a kept one?
static int qr_alone(uintptr_t ret) {
    for (int i = QR_ALONE; i <= QR_ALONE_IN; i++)
        if (ret - (uintptr_t)RAW(NATIVE_AT(qr_b, i)) < qr_b->fn[i].len) return 1;
    return 0;
}

// Before any view is placed: its entity (generation, index), bounds in the window, the window, who asked.
CP_HIDDEN __attribute__((used, noinline)) void oncord_qr_place(uint32_t gen, uint32_t index, const float *bounds, void *window, uintptr_t ret) {
    qr_window = window;
    qr_views++;
    qr_next.entity = gen | (uint64_t)index << 32;
    qr_next.x = bounds[0];
    qr_next.alone = qr_alone(ret);
    uint64_t v[3];
    if (qr_stack(v) && !v[2]) qr_frame++;   // in no other view: the window's own, a frame begins
    struct qr_row *r = qr_find(qr_next.entity);
    if (r) qr_place(r, qr_next.x, qr_next.alone);
}

// The detour on QR_PLACE: calls oncord_qr_place, then goes on with everything as it was. Its
// arguments: (out, generation, index, _, bounds, ...), the window is the 14th.
CP_HIDDEN void *oncord_qr_orig_place;
#if CP_HAVE_STUB
#if NATIVE_WINDOWS
__asm__(
    ".text\n"
    ".p2align 4\n"
    "oncord_qr_place_stub:\n"        // (out: rcx, generation: edx, index: r8d, r9, then the stack)
    "    push %rcx\n"
    "    push %rdx\n"
    "    push %r8\n"
    "    push %r9\n"
    "    sub $0x28, %rsp\n"
    "    mov %edx, %ecx\n"
    "    mov %r8d, %edx\n"
    "    mov 0x70(%rsp), %r8\n"
    "    mov 0xb8(%rsp), %r9\n"
    "    mov 0x48(%rsp), %rax\n"     // the return address
    "    mov %rax, 0x20(%rsp)\n"
    "    call oncord_qr_place\n"
    "    add $0x28, %rsp\n"
    "    pop %r9\n"
    "    pop %r8\n"
    "    pop %rdx\n"
    "    pop %rcx\n"
    "    jmp *oncord_qr_orig_place(%rip)\n");
#elif NATIVE_LINUX
__asm__(
    ".text\n"
    ".p2align 4\n"
    ".hidden oncord_qr_place_stub\n"
    "oncord_qr_place_stub:\n"        // (out: rdi, generation: esi, index: edx, rcx, bounds: r8, r9, then the stack)
    "    push %rdi\n"
    "    push %rsi\n"
    "    push %rdx\n"
    "    push %rcx\n"
    "    push %r8\n"
    "    push %r9\n"
    "    sub $8, %rsp\n"
    "    mov %esi, %edi\n"
    "    mov %edx, %esi\n"
    "    mov %r8, %rdx\n"
    "    mov 0x78(%rsp), %rcx\n"
    "    mov 0x38(%rsp), %r8\n"      // the return address
    "    call oncord_qr_place\n"
    "    add $8, %rsp\n"
    "    pop %r9\n"
    "    pop %r8\n"
    "    pop %rcx\n"
    "    pop %rdx\n"
    "    pop %rsi\n"
    "    pop %rdi\n"
    "    jmp *oncord_qr_orig_place(%rip)\n");
#else
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_qr_place_stub\n"
    "_oncord_qr_place_stub:\n"       // (out: x8, generation: w0, index: w1, x2, bounds: x3, .., x7, then the stack)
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
    "    mov x2, x3\n"
    "    ldr x3, [sp, #0x80]\n"
    "    mov x4, x30\n"              // the return address
    "    bl _oncord_qr_place\n"
    "    ldp x0, x1, [sp, #0x10]\n"
    "    ldp x2, x3, [sp, #0x20]\n"
    "    ldp x4, x5, [sp, #0x30]\n"
    "    ldp x6, x7, [sp, #0x40]\n"
    "    ldr x8, [sp, #0x50]\n"
    "    ldp x29, x30, [sp], #0x60\n"
    "    adrp x16, _oncord_qr_orig_place@PAGE\n"
    "    ldr x16, [x16, _oncord_qr_orig_place@PAGEOFF]\n"
#if defined(__arm64e__)
    "    braaz x16\n"
#else
    "    br x16\n"
#endif
    "    .cfi_endproc\n");
#endif
void oncord_qr_place_stub(void);
#define QR_STUB ((void *)oncord_qr_place_stub)
#else
#define QR_STUB NULL
#endif

static int qr_event(void *window, uint8_t *event, void *app) {
    uint32_t tag;
    memcpy(&tag, event, 4);
    if (tag != CP_TAG_KEY_DOWN) return 0;
    const char *key;
    size_t len;
    memcpy(&key, event + CP_KEY_PTR, sizeof key);
    memcpy(&len, event + CP_KEY_LEN, sizeof len);
    char k[8] = {0};
    if (len < 2 || len >= sizeof k || !mem_read(k, key, len)) return 0;
    if (!strcmp(k, "escape") || !strcmp(k, "enter")) qr_target = 0;   // closed or sent
    if (!event[CP_KEY_CMD] || event[CP_KEY_ALT] || event[CP_KEY_NOT_CMD]) return 0;
    int up = !strcmp(k, "up");
    if (!up && strcmp(k, "down")) return 0;
    if (!native_on(QR_NAME)) return 0;
    int edit = event[CP_KEY_SHIFT] != 0;
    long long now = oncord_now_ms();
    if (now - qr_last > QR_IDLE || edit != qr_edit) qr_target = 0;
    uint64_t to = qr_pick(qr_target, up, edit);
    if (!to && qr_past_newest(qr_target, up, edit)) {   // down past the newest
        if (!qr_cancel(window, app)) return 0;
        LOG("QuickReply: reply closed\n");
        qr_target = 0;
        return 1;
    }
    if (!to) {   // why not, for the log: what's on screen
        int shown = 0, can = 0;
        for (size_t i = 0; i < qr_nrows; i++)
            if (qr_shown(&qr_rows[i])) shown++, can += qr_can(&qr_rows[i], edit);
        LOG("QuickReply: no message to %s (%d on screen, %d of them can be; from %llu)\n", edit ? "edit" : "reply to",
            shown, can, (unsigned long long)qr_target);
        return 0;
    }
    if (!cp_run(edit ? CP_CMD_EDIT : CP_CMD_REPLY, to, window, app)) return 0;
    qr_target = to;
    qr_edit = edit;
    qr_last = now;
    LOG("QuickReply: %s %llu\n", edit ? "editing" : "replying to", (unsigned long long)to);
    return 1;
}

static void qr_install(const struct native_build *b) {
    qr_b = b;
    if (cp_install(b, qr_event)) return;
    oncord_qr_orig_place = native_hook(b, QR_PLACE, QR_STUB);
    if (!oncord_qr_orig_place) return;   // no row is ever on screen, so no key is taken
    cp_on_row = qr_on_row;
    cp_on_pane = qr_on_pane;
    LOG("QuickReply: %s+Up/Down to reply, with Shift to edit\n", NATIVE_MAC ? "Cmd" : "Ctrl");
}

NATIVE_PLUGIN(quick_reply, "QuickReply", QR_BUILDS, QR_NFN, CP_NDATA, qr_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&quick_reply)
