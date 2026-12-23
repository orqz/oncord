// SPDX-License-Identifier: GPL-3.0-or-later
// ReadAllNotifications: a button under Home in the server list (rail.h). Same place as Vencord's
// readAllNotificationsButton. It only tells plugin.py about the click, which asks first. plugin.py
// writes native-read-all.txt:
//     @text<TAB>"Read All", or "Sure?" while its question is open

#include "../../preload/native/panel.h"
#include "../../preload/native/rail.h"
#include "native.addr.h"

#define RAN_NAME "ReadAllNotifications"
#define RAN_TEXT 13          // Mana's text style: 12 px, medium
#define RAN_HEIGHT 24
#define RAN_BELOW 6

static struct cr_table *ran_file;
static char ran_shown[32];   // the button's text as last built

static const char *ran_text(void) {
    const char *text = cr_opt(ran_file, "text");
    return text && *text && strlen(text) < sizeof ran_shown ? text : "Read All";
}

static float ran_measure(uint64_t *stamp) {
    cr_reload(ran_file);
    if (!native_on(RAN_NAME)) return 0;
    for (const char *p = ran_text(); *p; p++) *stamp = (*stamp ^ (uint8_t)*p) * 0x100000001b3ull;
    return RAN_HEIGHT + RAN_BELOW;
}

// The click carries the text it was made on, so "Read All" never answers the question.
static void ran_click(void) {
    char command[48];
    snprintf(command, sizeof command, "click %s", ran_shown);
    panel_request(RAN_NAME, command);
}

static int ran_build(void *any, void **cx) {
    if (!native_on(RAN_NAME)) return 0;
    bx_box line, button;
    uint8_t *l = bx_row(line, 0), *s = l ? bx_row(button, 0) : NULL;
    if (!s) return 0;
    snprintf(ran_shown, sizeof ran_shown, "%s", ran_text());
    l[BX_JUSTIFY] = 4;
    bx_side(l, BX_PADDING, BX_BOTTOM, RAN_BELOW);
    s[BX_JUSTIFY] = 4;
    bx_len(s, BX_SIZE + 8, RAN_HEIGHT);
    bx_side(s, BX_PADDING, BX_LEFT, 6);
    bx_side(s, BX_PADDING, BX_RIGHT, 6);
    bx_sides(s, BX_RADIUS, 6);
    bx_fill(s, bx_colour(cx, "background-mod-normal", 0x97979f1f));
    bx_text(button, ran_shown, RAN_TEXT, bx_colour(cx, "text-default", 0xdbdee1ff));
    bx_click(button, "oncord-read-all", ran_click);
    bx_add(line, button);
    bx_done(line, any);
    return 1;
}

static void ran_install(const struct native_build *b) {
    ran_file = cr_table("native-read-all.txt");
    if (rail_add(b, 1, ran_measure, ran_build)) fprintf(stderr, "[oncord] ReadAllNotifications: couldn't get into the server list, only in the servers' menus\n");
    else LOG("ReadAllNotifications: under Home\n");
}

NATIVE_PLUGIN(read_all_notifications, "ReadAllNotifications", RAN_BUILDS, RAN_NFN, RAN_NDATA, ran_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&read_all_notifications)
