// SPDX-License-Identifier: GPL-3.0-or-later
// HideMedia: what plugin.py can't do from outside. A message's stickers are left out here while its id
// is in native-hide-stickers.txt: Phoenix doesn't read stickers in a MESSAGE_UPDATE. And "media hidden"
// after the author's name (chat_rows.h) for the ids in native-hide-media.txt. A message drawn without a
// header has no name, so no label.

#include "../../preload/native/chat_rows.h"
#include "native.addr.h"

static struct cr_table *hm_table, *hm_sticker_table;

static void *hm_label(void *line, uint64_t message) {
    if (!native_on("HideMedia")) return line;
    return cr_label(line, message, hm_table);
}

#define HM_PROPS_ID 0x28
typedef void *(*hm_stickers_fn)(const uint8_t *props, void *cx);
typedef void *(*hm_node0_fn)(void);
static hm_stickers_fn hm_orig_stickers;
static hm_node0_fn hm_node;

static void *hm_stickers_hook(const uint8_t *props, void *cx) {
    uint64_t message = 0;
    if (props) memcpy(&message, props + HM_PROPS_ID, sizeof message);
    if (message && native_on("HideMedia") && cr_get(hm_sticker_table, message)) return hm_node();
    return hm_orig_stickers(props, cx);
}

// Tells plugin.py that stickers can be hidden, with Phoenix's pid (0: they can't)
static void hm_say_active(int pid) {
    char path[512];
    cr_path(path, sizeof path, "native-hide-media-active");
    FILE *f = fopen(path, "w");
    if (!f) return;
    fprintf(f, "%d\n", pid);
    fclose(f);
}

static void hm_install(const struct native_build *b) {
    hm_table = cr_table("native-hide-media.txt");
    hm_sticker_table = cr_table("native-hide-stickers.txt");
    cr_nodes(b, HM_NODE_NEW, HM_NODE_ADD, HM_TEXT_SET, HM_TEXT_HSLA);
    cr_styles(b, HM_NODE_STYLE);
    if (!hm_table || cr_hook_labels(b, HM_NAME, HM_LINE, HM_LINE2, hm_label)) fprintf(stderr, "[oncord] HideMedia: couldn't hook the names, no label there\n");
    else LOG("HideMedia: \"media hidden\" after names in message headers\n");
    hm_node = (hm_node0_fn)NATIVE_AT(b, HM_NODE_NEW);
    if (hm_sticker_table) hm_orig_stickers = (hm_stickers_fn)native_hook(b, HM_STICKERS, (void *)hm_stickers_hook);
    if (!hm_orig_stickers) fprintf(stderr, "[oncord] HideMedia: couldn't hook the stickers, they stay\n");
    hm_say_active(hm_orig_stickers ? (int)getpid() : 0);
}

NATIVE_PLUGIN(hide_media, "HideMedia", HM_BUILDS, HM_NFN, HM_NDATA, hm_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&hide_media)
