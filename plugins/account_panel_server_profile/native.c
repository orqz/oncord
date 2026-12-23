// SPDX-License-Identifier: GPL-3.0-or-later
// AccountPanelServerProfile: a right click on your avatar or name in the user panel opens your profile
// in the open server. plugin.py writes native-account-panel.txt: "@me<TAB>your id".

// Nothing here guesses a pointer:
// - where the mouse is: a box over the avatar and name (mouse.h) that only listens. Phoenix tells it about each
//   move, and whether anything is above it.
// - the workspace, which opens it: person_card.h.
// - the server: Phoenix's own question to the workspace. No open server: the clicks stay as they are.

#include "../../preload/native/mouse.h"
#include "../../preload/native/person_card.h"
#include "native.addr.h"

#define AP "AccountPanelServerProfile"
#define AP_RIGHT 3              // the button after CP_LEFT
#define AP_S_INSET 0x1c8        // StyleRefinement, as in dialog.h: top, right, bottom, left
#define AP_S_POSITION 0x275     // u8: 1 absolute

typedef void *(*ap_trigger_fn)(void *node, void *a, void *b, void *c);
static ap_trigger_fn ap_orig_trigger;
static struct cr_table *ap_file;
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

static int ap_run(struct pc_click *k, void *app) { return pc_run(k, app) && k->server; }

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
        struct pc_click ask = {.window = window};
        ap_pressed = 0;
        if (!ap_over || !native_on(AP) || !ap_me() || !ap_run(&ask, app)) return 0;
        ap_pressed = was;
    } else {
        if (ap_pressed != was) return 0;
        ap_pressed = 0;
    }
    if (swap) *button = was == CP_LEFT ? AP_RIGHT : CP_LEFT;
    if (tag == CP_TAG_MOUSE_DOWN || !ap_over || was != (swap ? CP_LEFT : AP_RIGHT)) return 0;
    struct pc_click go = {.person = ap_me(), .window = window};
    memcpy(go.at, event + CP_MOUSE_AT, sizeof go.at);
    int opened = ap_run(&go, app);
    LOG(AP ": %s\n", opened ? "opened" : "no server is open");
    return 0;
}

static void ap_install(const struct native_build *b) {
    const struct pc_rows card = {{b, AP_UPGRADE, AP_DROP, AP_UPDATE}, AP_TYPE, AP_NAME, AP_GUILD, AP_OPEN, AP_NAME_LEN};
    ap_file = cr_table("native-account-panel.txt");
    cr_styles(b, AP_NODE_STYLE);
    if (!bx_use(b, AP_TEXT_NEW, AP_TEXT_INTO_ANY, AP_STYLE_DEBUG) && !ms_use(b, AP_NODE_DATA, AP_NODE_RARE, AP_IS_OVER) &&
        !cp_install(b, ap_event) && !pc_use(&card, AP_OVERLAYS))
        ap_orig_trigger = (ap_trigger_fn)native_hook(b, AP_TRIGGER, (void *)ap_trigger);
    LOG(AP ": %s\n", ap_orig_trigger ? "hooked" : "couldn't hook");
}

NATIVE_PLUGIN(account_panel_server_profile, "AccountPanelServerProfile", AP_BUILDS, AP_NFN, AP_NDATA, ap_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&account_panel_server_profile)
