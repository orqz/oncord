// SPDX-License-Identifier: GPL-3.0-or-later
// Drawing over Discord's window, for InAppNotices and Oneko. The hooked functions are described in
// plugins/in_app_notices/native.addr.h. Each hook goes in once and runs every plugin's callback.

// OVERLAYS   the workspace's overlay list: (sret Vec<AnyElement>, ?, ?, scope, window, cx), scope
//            0xff for the main window. Elements a callback adds at the Vec's end draw over
//            Phoenix's overlays, at its start under them. On arm64 the Vec comes in x8: a thunk and
//            CALL_OUT.
// AUTH_PAGE  the sign-in screen's page builder: (theme state, flag, &args) -> its root node
#ifndef ONCORD_OVERLAY_H
#define ONCORD_OVERLAY_H

#define OV_MAIN_SCOPE 0xff   // the main window's overlays (other scopes: popout windows)
#define OV_MAX_CBS 8

// Phoenix's Vec<AnyElement> {cap, ptr, len}; an AnyElement is 32 bytes.
struct ov_vec {
    size_t cap;
    uint8_t *ptr;
    size_t len;
};

typedef void (*ov_list_cb)(struct ov_vec *v, void *window, void **cx);
typedef void *(*ov_auth_cb)(void *root, void *theme);

static ov_list_cb ov_list_cbs[OV_MAX_CBS];
static ov_auth_cb ov_auth_cbs[OV_MAX_CBS];
static int ov_nlist, ov_nauth;

typedef void *(*ov_overlays_fn)(void *sret, void *a, void *b, uintptr_t scope, void *window, void **cx);
typedef void *(*ov_auth_fn)(void *theme, uintptr_t flag, void *args);
static ov_overlays_fn ov_orig;
static ov_auth_fn ov_auth_orig;

static void *ov_overlays_hook(void *sret, void *a, void *b, uintptr_t scope, void *window, void **cx) {
#if NATIVE_MAC
    void *r = CALL_OUT(ov_orig, sret, a, b, scope, window, cx);
#else
    void *r = ov_orig(sret, a, b, scope, window, cx);
#endif
    if ((uint8_t)scope == OV_MAIN_SCOPE && sret)
        for (int i = 0; i < ov_nlist; i++) ov_list_cbs[i]((struct ov_vec *)sret, window, cx);
    return r;
}

static void *ov_auth_hook(void *theme, uintptr_t flag, void *args) {
    void *root = ov_auth_orig(theme, flag, args);
    for (int i = 0; root && i < ov_nauth; i++) root = ov_auth_cbs[i](root, theme);
    return root;
}

#if NATIVE_MAC
// x8 (the Vec) becomes the first argument, the rest move up one register.
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_ov_overlays_thunk\n"
    "_oncord_ov_overlays_thunk:\n"
    "    mov x5, x4\n"
    "    mov x4, x3\n"
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_ov_overlays\n");
void oncord_ov_overlays_thunk(void);
__attribute__((used, visibility("hidden"))) void *oncord_ov_overlays(void *sret, void *a, void *b, uintptr_t scope,
    void *window, void **cx) {
    return ov_overlays_hook(sret, a, b, scope, window, cx);
}
#define OV_DETOUR ((void *)oncord_ov_overlays_thunk)
#else
#define OV_DETOUR ((void *)ov_overlays_hook)
#endif

// Hooks function i (OVERLAYS) of the plugin's table once, and adds cb. 0 when cb will run.
static int ov_on_list(const struct native_build *b, int i, ov_list_cb cb) {
    if (!ov_orig) ov_orig = (ov_overlays_fn)native_hook(b, i, OV_DETOUR);
    if (!ov_orig || ov_nlist == OV_MAX_CBS) return -1;
    ov_list_cbs[ov_nlist++] = cb;
    return 0;
}

// The same for AUTH_PAGE.
static int ov_on_auth(const struct native_build *b, int i, ov_auth_cb cb) {
    if (!ov_auth_orig) ov_auth_orig = (ov_auth_fn)native_hook(b, i, (void *)ov_auth_hook);
    if (!ov_auth_orig || ov_nauth == OV_MAX_CBS) return -1;
    ov_auth_cbs[ov_nauth++] = cb;
    return 0;
}

#endif
