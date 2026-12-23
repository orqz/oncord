// SPDX-License-Identifier: GPL-3.0-or-later
// ShowHiddenThings: a mark after the names of people who are timed out, in chat (chat_rows.h).
// plugin.py writes native-hidden-chat.txt: message id<TAB>when its author's timeout ends, in unix
// seconds. A row keeps the mark of the moment it was built. Where
// ShowTimeoutDuration writes the time after a name, there is no second clock.

#include "../../preload/native/chat_rows.h"
#include "../../preload/native/redraw.h"

static struct cr_table *htc_file, *htc_times;

static void *htc_label(void *line, uint64_t message) {
    if (!native_on("ShowHiddenThings")) return line;
    if (native_on("ShowTimeoutDuration") && cr_get(htc_times, message)) return line;
    const char *ends = cr_get(htc_file, message);
    if (!ends || (long long)strtoull(ends, NULL, 10) * 1000 <= rd_wall_ms()) return line;
    return cr_after_name(line, cr_icon("icons/ClockX.svg", 0xf23f43ff));   // Discord's danger red
}

// 0 when names in chat get marks
static int htc_install(const struct native_build *b) {
    if (!fits(B, NODE_NEW) || !fits(B, SVG_NEW_STR) || !fits(B, SVG_CHILD)) return -1;
    htc_file = cr_table("native-hidden-chat.txt");
    htc_times = cr_table("native-timeouts.txt");
    cr_nodes(b, MLR_NODE_NEW, MLR_NODE_ADD, MLR_TEXT_SET, MLR_TEXT_HSLA);
    cr_styles(b, HTC_NODE_STYLE);
    return htc_file ? cr_hook_icons(b, HTC_NAME, HTC_LINE, HTC_LINE2, htc_label) : -1;
}
