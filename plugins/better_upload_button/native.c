// SPDX-License-Identifier: GPL-3.0-or-later
// BetterUploadButton: a click on the chat bar's "+" opens the file picker, Shift+click the menu.
// Nothing is sent until you press Enter.

// When the "+" popover's content is built (BUB_BUILD_A/B) right after a plain left press, we run
// the menu's "Upload a File" (BUB_OPEN) and give the popover the empty element. It's built again on
// each frame, so for the same press it stays empty until the builds stop for BUB_GONE ms.
// A press while the menu is open is one on an entry, or it closes the menu: it opens no picker.

#include "native.addr.h"

#define BUB_RECENT 1500          // ms from the press to the popover's build
#define BUB_GONE 1000            // ms without a build before the popover counts as closed
#define BUB_CLOSING 500          // ms after a press or Escape in the menu in which it may still be built

typedef void *(*bub_build_fn)(void *out, uint8_t *closure, void *window, void *cx);
typedef void *(*bub_open_fn)(uint8_t *weak, void **app, void *zst, void *window);
typedef void (*bub_err_drop_fn)(void **err);
typedef void (*bub_empty_fn)(void *tmp, const void *elem);
typedef void *(*bub_into_fn)(void *out, void *tmp);
typedef void (*bub_free_fn)(uint8_t *closure);

struct bub_press {
    uint64_t n;
    long long at;
    uint8_t shift;
    uint8_t menu;      // Phoenix's menu is open
    uint8_t in_menu;   // it was, at this press
    long long closed;  // when a press or Escape came in it, 0 after a press elsewhere
};

// The press the dialog was opened for. spent: its popover has closed, so one built later (opened
// from the keyboard, say) gets Phoenix's menu.
struct bub_used {
    uint64_t press;
    long long last;
    uint8_t spent;
};

// What a popover build does: 0 Phoenix's menu, 1 the empty element, 2 open the dialog, then the
// empty element
static int bub_decide(const struct bub_press *p, struct bub_used *u, long long now) {
    long long prev = u->last;
    u->last = now;
    if (!p->n) return 0;
    if (p->n == u->press) {
        if (u->spent) return 0;
        if (now - prev > BUB_GONE || now < prev) {
            u->spent = 1;
            return 0;
        }
        return 1;
    }
    if (p->shift || p->in_menu || now - p->at > BUB_RECENT || now < p->at) return 0;
    u->press = p->n;
    u->spent = 0;
    return 2;
}

static struct bub_press bub_press;
static struct bub_used bub_used;
static const struct native_build *bub_b;
static bub_build_fn bub_orig[2];
static const uint8_t *bub_elem;

static int bub_event(void *window, uint8_t *event, void *app) {
    (void)window;
    (void)app;
    uint32_t tag;
    memcpy(&tag, event, 4);
    if (tag == CP_TAG_KEY_DOWN && *(size_t *)(event + CP_KEY_LEN) == 6 &&
        !memcmp(*(const char **)(event + CP_KEY_PTR), "escape", 6)) {
        bub_press.menu = 0;
        bub_press.closed = oncord_now_ms();
    }
    if (tag == CP_TAG_MOUSE_DOWN && event[CP_MOUSE_BUTTON] == CP_LEFT) {
        bub_press.n++;
        bub_press.in_menu = bub_press.menu;
        bub_press.menu = 0;
        bub_press.at = oncord_now_ms();
        bub_press.shift = event[CP_MOUSE_SHIFT] != 0;
        bub_press.closed = bub_press.in_menu ? bub_press.at : 0;
    }
    return 0;                    // the press goes on to Phoenix as usual
}

static void *bub_build(int which, void *out, uint8_t *closure, void *window, void *cx) {
    int both = bub_orig[0] && bub_orig[1];   // if only one could be hooked, leave both as they are
    int what = both && native_on("BetterUploadButton") ? bub_decide(&bub_press, &bub_used, oncord_now_ms()) : 0;
    if (!what) {
        if (oncord_now_ms() - bub_press.closed > BUB_CLOSING) bub_press.menu = 1;
        return CALL_OUT(bub_orig[which], out, closure, window, cx);
    }
    if (what == 2) {
        void *app = cx;
        void *err = ((bub_open_fn)NATIVE_AT(bub_b, BUB_OPEN))(closure, &app, closure + 0x40, window);
        if (err) ((bub_err_drop_fn)NATIVE_AT(bub_b, CP_ERR_DROP))(&err);
        LOG("BetterUploadButton: %s\n", err ? "the chat pane is gone" : "opened the file picker");
    }
    uint8_t tmp[0x80] __attribute__((aligned(16)));
    CALL_OUT((bub_empty_fn)NATIVE_AT(bub_b, BUB_EMPTY), tmp, bub_elem);
    CALL_OUT((bub_into_fn)NATIVE_AT(bub_b, BUB_INTO), out, tmp);
    if (which) ((bub_free_fn)NATIVE_AT(bub_b, BUB_FREE_B))(closure);   // B owns its closure
    return out;
}

static void *bub_build_a(void *out, uint8_t *closure, void *window, void *cx) {
    return bub_build(0, out, closure, window, cx);
}
static void *bub_build_b(void *out, uint8_t *closure, void *window, void *cx) {
    return bub_build(1, out, closure, window, cx);
}

#if NATIVE_MAC
// arm64: the builders get `out` in x8; the thunks make it the first argument
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_bub_build_a_thunk\n"
    "_oncord_bub_build_a_thunk:\n"
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_bub_build_a\n"
    ".p2align 2\n"
    ".private_extern _oncord_bub_build_b_thunk\n"
    "_oncord_bub_build_b_thunk:\n"
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_bub_build_b\n");
void oncord_bub_build_a_thunk(void), oncord_bub_build_b_thunk(void);
__attribute__((used, visibility("hidden"))) void *oncord_bub_build_a(void *out, uint8_t *c, void *w, void *cx) {
    return bub_build_a(out, c, w, cx);
}
__attribute__((used, visibility("hidden"))) void *oncord_bub_build_b(void *out, uint8_t *c, void *w, void *cx) {
    return bub_build_b(out, c, w, cx);
}
#define BUB_DETOUR_A ((void *)oncord_bub_build_a_thunk)
#define BUB_DETOUR_B ((void *)oncord_bub_build_b_thunk)
#else
#define BUB_DETOUR_A ((void *)bub_build_a)
#define BUB_DETOUR_B ((void *)bub_build_b)
#endif

static void bub_install(const struct native_build *b) {
    bub_b = b;
    bub_elem = (const uint8_t *)NATIVE_DATA(b, BUB_ELEM) - 8;   // the row starts after its first word
    if (cp_install(b, bub_event)) return;
    bub_orig[0] = (bub_build_fn)native_hook(b, BUB_BUILD_A, BUB_DETOUR_A);
    bub_orig[1] = (bub_build_fn)native_hook(b, BUB_BUILD_B, BUB_DETOUR_B);
    if (!bub_orig[0] || !bub_orig[1]) {
        LOG("BetterUploadButton: hook failed\n");
        return;
    }
    LOG("BetterUploadButton: a click on + picks files, Shift+click shows the menu\n");
}

NATIVE_PLUGIN(better_upload_button, "BetterUploadButton", BUB_BUILDS, BUB_NFN, BUB_NDATA, bub_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&better_upload_button)
