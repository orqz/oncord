// SPDX-License-Identifier: GPL-3.0-or-later
// ReplyTimestamp: a reply's preview shows when the message it answers was sent (chat_rows.h). Same
// idea as Vencord's replyTimestamp. plugin.py writes native-reply-timestamps.txt; a message that
// wasn't loaded or was deleted has none.

#include "../../preload/native/chat_rows.h"
#include "native.addr.h"

static struct cr_table *rt_table;

static void *rt_reply(void *node, uint64_t message) {
    if (!native_on("ReplyTimestamp")) return node;
    const char *text = cr_get(rt_table, message);
    if (!text || !*text) return node;
    return cr_add(node, cr_text_node(text, cr_rgb(cr_opt(rt_table, "color"))));
}

static void rt_install(const struct native_build *b) {
    rt_table = cr_table("native-reply-timestamps.txt");
    cr_nodes(b, RT_NODE_NEW, RT_NODE_ADD, RT_TEXT_SET, RT_TEXT_HSLA);
    if (cr_hook_replies(b, RT_REPLY, rt_reply)) fprintf(stderr, "[oncord] ReplyTimestamp: couldn't hook, off\n");
    else LOG("ReplyTimestamp: times on reply previews\n");
}

NATIVE_PLUGIN(reply_timestamp, "ReplyTimestamp", RT_BUILDS, RT_NFN, RT_NDATA, rt_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&reply_timestamp)
