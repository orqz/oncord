// SPDX-License-Identifier: GPL-3.0-or-later
// BetterFolders: opening a server folder closes the other open ones, the closeOthers option of
// Vencord's betterFolders.

// The hook on the folder's click listener saves the others closed with Phoenix's own setter, then
// the listener opens the clicked one and redraws the list. The keyboard and the folder's menu go
// through another function, so they close nothing.

#include "native.addr.h"

typedef void (*bf_click_fn)(void *closure, uint8_t *rail, void *event, void *cx);
typedef void *(*bf_client_fn)(void *cx);
typedef void *(*bf_store_fn)(void *client);
typedef void (*bf_set_open_fn)(void *store, uint64_t folder, uint8_t open);

static const struct native_build *bf_b;
static bf_click_fn bf_orig_click, bf_orig_click2;

static int bf_close_others;

static void bf_load(void) {
    const char *v = native_setting("BetterFolders", "closeOthers", "bool");
    bf_close_others = v && v[0] == '1';
}

// Rail's set of open folders (hashbrown's RawTable, as contains() reads it)
struct bf_set {
    const uint8_t *ctrl;
    size_t mask, growth_left, items;
};
#define BF_MOST 256

// Fills ids[] with the open folders and returns how many, -1 if the set looks wrong.
static int bf_open_ids(const struct bf_set *set, uint64_t *ids) {
    size_t buckets = set->mask + 1;
    if (!set->ctrl || !set->items) return 0;
    if ((buckets & set->mask) || buckets > (1u << 16) || set->items > buckets || set->items > BF_MOST) return -1;
    int n = 0;
    for (size_t i = 0; i < buckets; i++)
        if (!(set->ctrl[i] & 0x80)) {           // in use: its id sits below the control bytes
            if (n == BF_MOST) return -1;
            ids[n++] = ((const uint64_t *)set->ctrl)[-(ptrdiff_t)i - 1];
        }
    return (size_t)n == set->items ? n : -1;
}

static void bf_before_click(void *closure, uint8_t *rail, void *cx) {
    if (!native_on("BetterFolders")) return;
    bf_load();
    if (!bf_close_others || !closure || !rail || !cx) return;
    const uint64_t *clicked = *(const uint64_t *const *)closure;
    if (!clicked) return;
    uint64_t ids[BF_MOST];
    int n = bf_open_ids((const struct bf_set *)(rail + 0x8a8), ids);
    if (n <= 0) return;
    for (int i = 0; i < n; i++)
        if (ids[i] == *clicked) return;          // this click closes it
    void *client = ((bf_client_fn)NATIVE_AT(bf_b, BF_CLIENT))(cx);
    if (!client) return;
    void *store = ((bf_store_fn)NATIVE_AT(bf_b, BF_STORE))(client);
    for (int i = 0; i < n; i++)
        ((bf_set_open_fn)NATIVE_AT(bf_b, BF_SET_OPEN))(store, ids[i], 0);
}

static void bf_click_hook(void *closure, uint8_t *rail, void *event, void *cx) {
    bf_before_click(closure, rail, cx);
    bf_orig_click(closure, rail, event, cx);
}

static void bf_click2_hook(void *closure, uint8_t *rail, void *event, void *cx) {
    bf_before_click(closure, rail, cx);
    bf_orig_click2(closure, rail, event, cx);
}

static void bf_install(const struct native_build *b) {
    bf_b = b;
    bf_orig_click = (bf_click_fn)native_hook(b, BF_CLICK, (void *)bf_click_hook);
    if (!bf_orig_click) {
        fprintf(stderr, "[oncord] BetterFolders: couldn't hook the folder click, off\n");
        return;
    }
    if (b->fn[BF_CLICK2].addr) {   // macOS: the listener's twin
        bf_orig_click2 = (bf_click_fn)native_hook(b, BF_CLICK2, (void *)bf_click2_hook);
        if (!bf_orig_click2) fprintf(stderr, "[oncord] BetterFolders: couldn't hook the second folder click\n");
    }
    LOG("BetterFolders: hooked the folder click\n");
}

NATIVE_PLUGIN(better_folders, "BetterFolders", BF_BUILDS, BF_NFN, BF_NDATA, bf_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&better_folders)
