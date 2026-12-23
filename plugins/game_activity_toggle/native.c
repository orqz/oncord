// SPDX-License-Identifier: GPL-3.0-or-later
// GameActivityToggle: a button left of the microphone, or above it (panel.h), for the plugin's setting. A click
// writes "!GameActivityToggle<TAB>on" or "off" to native-requests.txt, and plugin.py sets it.

#include "../../preload/native/panel.h"
#include "native.addr.h"

#define GAT "GameActivityToggle"
#define GAT_SETTLE_MS 3000

// What a click asked for shows at once, until the setting has it (or didn't take it).
static int gat_wanted = -1;
static long long gat_until;

static int gat_shows(void) {
    int on = native_setting_on(GAT, "showCurrentGame", 1);
    if (gat_wanted == on || oncord_now_ms() > gat_until) gat_wanted = -1;
    return gat_wanted >= 0 ? gat_wanted : on;
}

static void gat_fill(struct panel_button *now) {
    int on = gat_shows();
    now->icon = on ? "GameController" : CONTROLLER_OFF_ICON;
    now->tip = on ? "Hide game activity" : "Show game activity";
    now->text = on ? "Game activity on" : "Game activity off";
    now->off = !on;
}

static void gat_click(void) {
    gat_wanted = !gat_shows();
    gat_until = oncord_now_ms() + GAT_SETTLE_MS;
    panel_request(GAT, gat_wanted ? "on" : "off");
}

static void gat_install(const struct native_build *b) {
    if (panel_beside(b, GAT_PAIR, GAT_TIP, GAT, gat_fill, gat_click)) fprintf(stderr, "[oncord] " GAT ": couldn't get into the user panel, no button\n");
    else LOG(GAT ": beside the microphone\n");
}

NATIVE_PLUGIN(game_activity_toggle, "GameActivityToggle", GAT_BUILDS, GAT_NFN, GAT_NDATA, gat_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&game_activity_toggle)
