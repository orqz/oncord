// SPDX-License-Identifier: GPL-3.0-or-later
// No tag in a message's header and in the line above a reply. Phoenix keeps the author's tag in
// every message it has stored, also on disk: what the proxy sends later doesn't change it.
// plugin.py writes native-no-server-tags.txt: @me<TAB>your own id, whose tag stays.

#include "../../preload/native/chat_rows.h"
#include "native.addr.h"

static struct cr_table *nst_table;

static int nst_hide(uint64_t author) {
    if (!native_on("NoServerTags")) return 0;
    cr_reload(nst_table);
    const char *me = cr_opt(nst_table, "me");
    return !me || !author || strtoull(me, NULL, 10) != author;
}

static void nst_install(const struct native_build *b) {
    nst_table = cr_table("native-no-server-tags.txt");
    cr_no_tag = nst_hide;
    int replies = !cr_hook_previews(b, NST_REPLY), heads = !cr_hook_head(b, NST_HEAD);
    if (!replies || !heads)
        fprintf(stderr, "[oncord] NoServerTags: couldn't hook%s%s, stored tags stay there\n", replies ? "" : " replies",
            heads ? "" : " headers");
    else LOG("NoServerTags: no stored tags\n");
}

NATIVE_PLUGIN(no_server_tags, "NoServerTags", NST_BUILDS, NST_NFN, NST_NDATA, nst_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&no_server_tags)
