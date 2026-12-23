// SPDX-License-Identifier: GPL-3.0-or-later
// HideMedia: "media hidden" after the author's name (chat_rows.h) of a message whose media you hid.
// plugin.py strips the media and writes
// native-hide-media.txt. A message drawn without a header has no name, so no label.

#include "../../preload/native/chat_rows.h"
#include "native.addr.h"

static struct cr_table *hm_table;

static void *hm_label(void *line, uint64_t message) {
    if (!native_on("HideMedia")) return line;
    return cr_label(line, message, hm_table);
}

static void hm_install(const struct native_build *b) {
    hm_table = cr_table("native-hide-media.txt");
    cr_nodes(b, HM_NODE_NEW, HM_NODE_ADD, HM_TEXT_SET, HM_TEXT_HSLA);
    cr_styles(b, HM_NODE_STYLE);
    if (!hm_table || cr_hook_labels(b, HM_NAME, HM_LINE, HM_LINE2, hm_label)) fprintf(stderr, "[oncord] HideMedia: couldn't hook, off\n");
    else LOG("HideMedia: \"media hidden\" after names in message headers\n");
}

NATIVE_PLUGIN(hide_media, "HideMedia", HM_BUILDS, HM_NFN, HM_NDATA, hm_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&hide_media)
