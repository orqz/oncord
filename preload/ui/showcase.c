// SPDX-License-Identifier: GPL-3.0-or-later
// ONCORD_NATIVE_SHOWCASE=0 to 4: that tab (ui.h) on the sign-in screen, for CI, which has no
// account.
// The switches work: the sign-in view gets their clicks, so its handler is hooked like
// PhoenixPage's.
#if !defined(_WIN32) && !defined(__APPLE__)   // Windows, macOS: in their native_builds.h
static const uint8_t LOGIN_FORM_START[17] = {
    // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x788
    0x55,
    0x41,
    0x57,
    0x41,
    0x56,
    0x41,
    0x55,
    0x41,
    0x54,
    0x53,
    0x48,
    0x81,
    0xec,
    0x88,
    0x07,
    0x00,
    0x00,
};
static const uint8_t LOGIN_MSG_START[14] = {
    // push r15, r14, r12, rbx; sub rsp, 0x58; mov rbx, rcx
    0x41,
    0x57,
    0x41,
    0x56,
    0x41,
    0x54,
    0x53,
    0x48,
    0x83,
    0xec,
    0x58,
    0x48,
    0x89,
    0xcb,
};
static const uint8_t QR_COLUMN_START[17] = {
    // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x668
    0x55,
    0x41,
    0x57,
    0x41,
    0x56,
    0x41,
    0x55,
    0x41,
    0x54,
    0x53,
    0x48,
    0x81,
    0xec,
    0x68,
    0x06,
    0x00,
    0x00,
};
#endif
static void *(*orig_login_form)(void *view, void *a, void *style);
static phx_msg_fn orig_login_msg;

static const char *showcase_open;   // ONCORD_NATIVE_SHOWCASE_OPEN: a plugin whose settings show

static void *login_form_hook(void *view, void *a, void *style) {
    (void)view;
    (void)a;
    if (showcase_open) {
        load_state();
        for (size_t i = 0; i < nplugins; i++)
            if (!strcmp(plugins[i].name, showcase_open)) open_plugin = (long)i, open_name = showcase_open;
    }
    // signed out, no names are drawn, so at least check the device icons' lookup
    if (orig_name_render && !icons_checked) find_icons();
    return ((node1_fn)at(NODE_FULL))(view_page_styled(style));   // as wide as the form
}

static void *qr_column_hook(void) {   // the QR side: left empty to give oncord's page the room
    return ((node0_fn)at(NODE_NEW))();
}

static void login_msg_hook(void *view, void **msg, void *cx, void *window) {
    if (search_msg(msg)) return;
    uint64_t *m = our_msg(msg);
    if (m) {
        take_msg(m);
        return;
    }
    orig_login_msg(view, msg, cx, window);
}

static void install_showcase(void) {
    const char *tab = getenv("ONCORD_NATIVE_SHOWCASE");
    if (!tab || !*tab) return;
    for (int i = NVIEW; i < NSHOW; i++)
        if (!fits(B, i)) {
            fprintf(stderr, "[oncord] showcase: not in this Phoenix build\n");
            return;
        }
    oncord_tab = (int)((unsigned)atoi(tab) % NTABS);
    // the sign-in box is small: the first few rows, and for screenshots a search or a plugin's
    // settings
    const char *rows = getenv("ONCORD_NATIVE_SHOWCASE_ROWS"), *find = getenv("ONCORD_NATIVE_SHOWCASE_SEARCH");
    max_rows = rows && *rows ? (size_t)atoi(rows) : 4;
    if (find) search = find;
    showcase_open = getenv("ONCORD_NATIVE_SHOWCASE_OPEN");
    orig_login_msg = hook(at(LOGIN_MSG), LOGIN_MSG_START, sizeof LOGIN_MSG_START, (void *)login_msg_hook);
    if (orig_login_msg)
        orig_login_form = hook(at(LOGIN_FORM), LOGIN_FORM_START, sizeof LOGIN_FORM_START, (void *)login_form_hook);
    if (orig_login_form) hook(at(QR_COLUMN), QR_COLUMN_START, sizeof QR_COLUMN_START, (void *)qr_column_hook);
    fprintf(stderr, "[oncord] showcase: %s (tab %d)\n", orig_login_form ? "oncord's page in the sign-in form's place" : "couldn't hook the sign-in screen", oncord_tab);
}
