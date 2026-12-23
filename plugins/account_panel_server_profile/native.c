// SPDX-License-Identifier: GPL-3.0-or-later
// AccountPanelServerProfile: a right click on your avatar or name in the user panel opens your profile
// in the open server. plugin.py writes native-account-panel.txt: "@me<TAB>your id".

// Nothing here guesses a pointer:
// - where the mouse is: a box over the avatar and name (mouse.h) that only listens. Phoenix tells it about each
//   move, and whether anything is above it.
// - the workspace: a Context keeps its view's handle, and the overlay list (overlay.h) is built with the
//   workspace's. The handle's TypeId and ref counts are checked, and Phoenix borrows the view itself (view.h).
// - the server: Phoenix's own question to the workspace. No open server: the clicks stay as they are.

#include "../../preload/native/mouse.h"
#include "native.addr.h"

#define AP "AccountPanelServerProfile"
#define AP_RIGHT 3              // the button after CP_LEFT
#define AP_S_INSET 0x1c8        // StyleRefinement, as in dialog.h: top, right, bottom, left
#define AP_S_POSITION 0x275     // u8: 1 absolute

typedef void *(*ap_trigger_fn)(void *node, void *a, void *b, void *c);
typedef void (*ap_open_fn)(void *workspace, uint64_t user, uint64_t has_channel, uint64_t channel, float x, float y, void *window, void **cx);
static ap_trigger_fn ap_orig_trigger;
static struct view_rows ap_rows = {NULL, AP_UPGRADE, AP_DROP, AP_UPDATE};
static struct cr_table *ap_file;
static uint8_t ap_workspace[CP_HANDLE] __attribute__((aligned(8)));
static int ap_have_workspace;
static int ap_over;             // the last move of the mouse ended on the avatar or name
static int ap_pressed;          // the button that went down there, 0 none

static void ap_heard(int which, const struct ms_event *e) {
    (void)which;
    if (e->kind == MS_MOVE) ap_over = e->over;
}

static void ap_box(bx_box box, int which) {
    uint8_t *s = bx_new(box);
    if (!s) return;
    cr_put(s, BX_SIZE, 2, 1);   // all of the node
    cr_put(s, BX_SIZE + 8, 2, 1);
    ms_listen(box, ap_heard, which);
}

static void *ap_trigger(void *node, void *a, void *b, void *c) {
    void *trigger = ap_orig_trigger(node, a, b, c);
    if (!trigger || !native_on(AP)) return trigger;
    void *ear = NEW();
    uint8_t *s = cr_node_style(&ear);
    s[AP_S_POSITION] = 1;
    for (int k = 0; k < 4; k++) cr_put(s, AP_S_INSET + 8 * (size_t)k, 0, 0);
    ms_node(ear, ap_box, 0);
    return ADD(trigger, ear);
}

static void ap_overlays(struct ov_vec *v, void *window, void **cx) {
    (void)v;
    (void)window;
    const uint8_t *handle = (const uint8_t *)(cx + 1);
    ap_have_workspace = cx && !memcmp(handle + 16, NATIVE_DATA(ap_rows.b, AP_TYPE), 16) && cp_handle_ok(handle);
    if (ap_have_workspace) memcpy(ap_workspace, handle, CP_HANDLE);
}

struct ap_click {
    uint64_t me;                // 0: only ask if a server is open
    float at[2];
    void *window;
    int server;
};
static void ap_go(void *data, uint8_t *workspace, void **cx) {
    struct ap_click *k = data;
    k->server = view_id(NATIVE_AT(ap_rows.b, AP_GUILD), workspace, cx[0]) != 0;
    if (k->server && k->me) ((ap_open_fn)NATIVE_AT(ap_rows.b, AP_OPEN))(workspace, k->me, 0, 0, k->at[0], k->at[1], k->window, cx);
}
static int ap_run(struct ap_click *k, void *app) {
    if (!ap_have_workspace || !cp_handle_ok(ap_workspace)) return 0;
    return view_update(&ap_rows, app, ap_workspace, NATIVE_DATA(ap_rows.b, AP_TYPE), (const char *)NATIVE_DATA(ap_rows.b, AP_NAME),
               AP_NAME_LEN, ap_go, k) &&
        k->server;
}

static uint64_t ap_me(void) {
    cr_reload(ap_file);
    const char *id = cr_opt(ap_file, "me");
    return id ? strtoull(id, NULL, 10) : 0;
}

// Phoenix gets each event too, so it still closes what a click beside it closes. With the two buttons
// swapped it gets the other button, both down and up: a right click is then its left click.
static int ap_event(void *window, uint8_t *event, void *app) {
    uint32_t tag;
    memcpy(&tag, event, sizeof tag);
    if (tag == CP_TAG_MOUSE_MOVE) ap_over = 0;   // ap_heard says it again if it still is
    if (tag != CP_TAG_MOUSE_DOWN && tag != CP_TAG_MOUSE_UP) return 0;
    uint8_t *button = event + CP_MOUSE_BUTTON;
    if (*button != CP_LEFT && *button != AP_RIGHT) return 0;
    int swap = native_setting_on(AP, "prioritizeServerProfile", 0), was = *button;
    if (tag == CP_TAG_MOUSE_DOWN) {
        struct ap_click ask = {.window = window};
        ap_pressed = 0;
        if (!ap_over || !native_on(AP) || !ap_me() || !ap_run(&ask, app)) return 0;
        ap_pressed = was;
    } else {
        if (ap_pressed != was) return 0;
        ap_pressed = 0;
    }
    if (swap) *button = was == CP_LEFT ? AP_RIGHT : CP_LEFT;
    if (tag == CP_TAG_MOUSE_DOWN || !ap_over || was != (swap ? CP_LEFT : AP_RIGHT)) return 0;
    struct ap_click go = {.me = ap_me(), .window = window};
    memcpy(go.at, event + CP_MOUSE_AT, sizeof go.at);
    int opened = ap_run(&go, app);
    LOG(AP ": %s\n", opened ? "opened" : "no server is open");
    return 0;
}

static void ap_install(const struct native_build *b) {
    ap_rows.b = b;
    ap_file = cr_table("native-account-panel.txt");
    cr_styles(b, AP_NODE_STYLE);
    if (!bx_use(b, AP_TEXT_NEW, AP_TEXT_INTO_ANY, AP_STYLE_DEBUG) && !ms_use(b, AP_NODE_DATA, AP_NODE_RARE, AP_IS_OVER) &&
        !cp_install(b, ap_event) && !ov_on_list(b, AP_OVERLAYS, ap_overlays))
        ap_orig_trigger = (ap_trigger_fn)native_hook(b, AP_TRIGGER, (void *)ap_trigger);
    LOG(AP ": %s\n", ap_orig_trigger ? "hooked" : "couldn't hook");
}

NATIVE_PLUGIN(account_panel_server_profile, "AccountPanelServerProfile", AP_BUILDS, AP_NFN, AP_NDATA, ap_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&account_panel_server_profile)
