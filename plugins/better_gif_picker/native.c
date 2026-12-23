// SPDX-License-Identifier: GPL-3.0-or-later
// BetterGifPicker: the GIF picker opens on your favourites.

// Once a new picker view has its tiles, its message handler (BGP_HANDLE, hooked) is given the
// message of a click on Favorites. Once per view, so Back still shows the front page. Views are
// told apart by entity id, as addresses get reused. Never send the message from a render: the
// handler is where Phoenix updates the view.

#include "native.addr.h"

// The Favorites tile's index in a view, or -1 if it isn't there (yet).
static long bgp_favorites_tile(const uint8_t *view) {
    const uint8_t *tiles = view ? *(const uint8_t *const *)(view + BGP_TILES) : NULL;
    if (!tiles) return -1;
    const uint8_t *list = *(const uint8_t *const *)(tiles + BGP_TILES_PTR);
    size_t n = *(const size_t *)(tiles + BGP_TILES_LEN);
    if (!list || n > 256) return -1;
    for (size_t i = 0; i < n; i++)
        if (list[i * BGP_TILE_SIZE + BGP_TILE_KIND] == BGP_KIND_FAVORITES) return (long)i;
    return -1;
}

// The latest views, and whether each is done with (favourites opened, or you did something in it)
#define BGP_SEEN 16
static struct {
    uint64_t id;
    uint8_t done;
} bgp_seen[BGP_SEEN];
static unsigned bgp_next;

static int bgp_slot(uint64_t id) {
    for (int i = 0; i < BGP_SEEN; i++)
        if (bgp_seen[i].id == id) return i;
    int i = (int)(bgp_next++ % BGP_SEEN);
    bgp_seen[i].id = id, bgp_seen[i].done = 0;
    return i;
}

typedef void (*bgp_handle_fn)(void *view, const void *msg, void *cx);
static bgp_handle_fn bgp_orig;

static void bgp_handle(void *view, const void *msg, void *cx) {
    uint64_t id = *(const uint64_t *)((const uint8_t *)cx + BGP_CX_ID);
    uint8_t kind = *(const uint8_t *)msg;
    int s = bgp_slot(id);
    if (!native_on("BetterGifPicker") || kind == BGP_MSG_SEARCH || kind == BGP_MSG_BACK || kind == BGP_MSG_TILE)
        bgp_seen[s].done = 1;      // a view seen while off stays as Phoenix shows it
    bgp_orig(view, msg, cx);
    s = bgp_slot(id);
    if (bgp_seen[s].done || ((const uint8_t *)view)[BGP_PAGE] != BGP_PAGE_FRONT) return;
    long tile = bgp_favorites_tile(view);
    if (tile < 0) return;          // no tiles yet, try again at the next message
    bgp_seen[s].done = 1;
    uint64_t click[BGP_MSG_SIZE / 8] = {BGP_MSG_TILE, (uint64_t)tile};
    bgp_orig(view, click, cx);
}

static void bgp_install(const struct native_build *b) {
    bgp_orig = (bgp_handle_fn)native_hook(b, BGP_HANDLE, (void *)bgp_handle);
    LOG("BetterGifPicker: %s\n", bgp_orig ? "hooked" : "couldn't hook");
}

NATIVE_PLUGIN(better_gif_picker, "BetterGifPicker", BGP_BUILDS, BGP_NFN, BGP_NDATA, bgp_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&better_gif_picker)
