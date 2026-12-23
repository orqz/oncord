// SPDX-License-Identifier: GPL-3.0-or-later
// ShowHiddenThings: a mark after the names of members who are timed out, in the member list
// (member_list.h) and in chat (native.chat.c). For the list plugin.py writes
// native-hidden-timeouts.txt and takes a timeout out when it ends:
//     user id<TAB>server id server id

#include "../../preload/native/member_list.h"
#include "native.addr.h"
#include "native.chat.c"

static struct cr_table *sht_file;

static uint64_t sht_value(uint64_t server, uint64_t user) {
    const char *p = server && native_on("ShowHiddenThings") ? cr_get(sht_file, user) : NULL;
    while (p && *p) {
        char *end;
        if (strtoull(p, &end, 10) == server) return 1;
        if (end == p) break;
        p = end;
    }
    return 0;
}

static void *sht_draw(uint64_t value, void **cx) {
    (void)value;
    return ml_icon("icons/ClockX.svg", bx_colour(cx, "status-danger", 0xf23f43ff), 16);
}

static void sht_install(const struct native_build *b) {
    sht_file = cr_table("native-hidden-timeouts.txt");
    if (ml_after_names(b, 1, sht_value, sht_draw)) fprintf(stderr, "[oncord] ShowHiddenThings: couldn't mark names in the member list\n");
    else LOG("ShowHiddenThings: timeouts in the member list\n");
    if (htc_install(b)) fprintf(stderr, "[oncord] ShowHiddenThings: couldn't mark names in chat\n");
    else LOG("ShowHiddenThings: timeouts in chat\n");
}

NATIVE_PLUGIN(show_hidden_things, "ShowHiddenThings", SHT_BUILDS, SHT_NFN, SHT_NDATA, sht_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&show_hidden_things)
