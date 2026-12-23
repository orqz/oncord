// SPDX-License-Identifier: GPL-3.0-or-later
// ShowTimeoutDuration: "timed out until 21:30" after the name of a member who is timed out
// (chat_rows.h). plugin.py writes native-timeouts.txt.

#include "../../preload/native/chat_rows.h"
#include "native.addr.h"

static struct cr_table *std_table;

static void *std_label(void *line, uint64_t message) {
    if (!native_on("ShowTimeoutDuration")) return line;
    return cr_label(line, message, std_table);
}

static void std_install(const struct native_build *b) {
    std_table = cr_table("native-timeouts.txt");
    cr_nodes(b, STD_NODE_NEW, STD_NODE_ADD, STD_TEXT_SET, STD_TEXT_HSLA);
    cr_styles(b, STD_NODE_STYLE);
    if (!std_table || cr_hook_labels(b, STD_NAME, STD_LINE, STD_LINE2, std_label)) fprintf(stderr, "[oncord] ShowTimeoutDuration: couldn't hook, off\n");
    else LOG("ShowTimeoutDuration: labels after names in message headers\n");
}

NATIVE_PLUGIN(show_timeout_duration, "ShowTimeoutDuration", STD_BUILDS, STD_NFN, STD_NDATA, std_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&show_timeout_duration)
