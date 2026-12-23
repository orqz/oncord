// SPDX-License-Identifier: GPL-3.0-or-later
// UserMessagesPronouns: the author's pronouns after their name in chat (chat_rows.h), "• she/her".
// plugin.py writes native-pronouns.txt.

#include "../../preload/native/chat_rows.h"
#include "native.addr.h"

static struct cr_table *ump_table;

static void *ump_label(void *line, uint64_t message) {
    if (!native_on("UserMessagesPronouns")) return line;
    return cr_label(line, message, ump_table);
}

static void ump_install(const struct native_build *b) {
    ump_table = cr_table("native-pronouns.txt");
    cr_nodes(b, UMP_NODE_NEW, UMP_NODE_ADD, UMP_TEXT_SET, UMP_TEXT_HSLA);
    cr_styles(b, UMP_NODE_STYLE);
    if (!ump_table || cr_hook_labels(b, UMP_NAME, UMP_LINE, UMP_LINE2, ump_label)) fprintf(stderr, "[oncord] UserMessagesPronouns: couldn't hook, off\n");
    else LOG("UserMessagesPronouns: labels after names in message headers\n");
}

NATIVE_PLUGIN(user_messages_pronouns, "UserMessagesPronouns", UMP_BUILDS, UMP_NFN, UMP_NDATA, ump_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&user_messages_pronouns)
