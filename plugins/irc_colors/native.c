// SPDX-License-Identifier: GPL-3.0-or-later
// IrcColors: each person's name in chat in a colour of its own (chat_rows.h). plugin.py writes each message's colour to native-irc-colors.txt;
// "@only_uncoloured 1" in it leaves names that have a role colour.

#include "../../preload/native/chat_rows.h"
#include "native.addr.h"

static struct cr_table *irc_table;

static int irc_color(uint64_t message, int coloured, uint32_t *rgba) {
    if (!native_on("IrcColors")) return 0;
    uint32_t c = cr_rgb(cr_get(irc_table, message));
    if (!c) return 0;
    const char *only = cr_opt(irc_table, "only_uncoloured");
    if (coloured && only && *only == '1') return 0;
    *rgba = c;
    return 1;
}

static void irc_install(const struct native_build *b) {
    irc_table = cr_table("native-irc-colors.txt");
    if (cr_hook_names(b, IRC_NAME, irc_color)) fprintf(stderr, "[oncord] IrcColors: couldn't hook, off\n");
    else LOG("IrcColors: colours names in message headers\n");
}

NATIVE_PLUGIN(irc_colors, "IrcColors", IRC_BUILDS, IRC_NFN, IRC_NDATA, irc_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&irc_colors)
