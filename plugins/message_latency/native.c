// SPDX-License-Identifier: GPL-3.0-or-later
// MessageLatency: a label after the author's name of a message that reached Discord late ("3
// seconds late"). plugin.py writes
// native-message-latency.txt.

#include "../../preload/native/chat_rows.h"
#include "native.addr.h"

static struct cr_table *ml_table;

static void *ml_label(void *line, uint64_t message) {
    if (!native_on("MessageLatency")) return line;
    return cr_label(line, message, ml_table);
}

static void ml_install(const struct native_build *b) {
    ml_table = cr_table("native-message-latency.txt");
    cr_nodes(b, ML_NODE_NEW, ML_NODE_ADD, ML_TEXT_SET, ML_TEXT_HSLA);
    cr_styles(b, ML_NODE_STYLE);
    if (!ml_table || cr_hook_labels(b, ML_NAME, ML_LINE, ML_LINE2, ml_label)) fprintf(stderr, "[oncord] MessageLatency: couldn't hook, off\n");
    else LOG("MessageLatency: labels after names in message headers\n");
}

NATIVE_PLUGIN(message_latency, "MessageLatency", ML_BUILDS, ML_NFN, ML_NDATA, ml_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&message_latency)
