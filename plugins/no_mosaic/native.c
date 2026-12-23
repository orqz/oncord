// SPDX-License-Identifier: GPL-3.0-or-later
// NoMosaic: several images or videos in a message are stacked at full size instead of packed into a
// grid.

// Phoenix's media builder draws a single item unscaled. So the hook calls it once per item, with
// the model's items pointer moved and its count set to 1, and adds each element under the first.
// The other attachments and the clip notice wait for the last call, so they appear once.

#include "native.addr.h"

#define NM_ITEM 0x2d8         // an item's size (NM_ROWS' stride)
#define NM_ITEMS 0x08         // the model: items pointer, count, the other attachments' count
#define NM_COUNT 0x10
#define NM_OTHERS 0x28
#define NM_NO_NOTICE 0xa1     // set: no clip notice
#define NM_MOST 50            // more items than this isn't a real message (10 at most): left alone

typedef void *(*nm_mosaic_fn)(void *self, uint8_t *model, void *cx);
typedef void *(*nm_child_fn)(void *column, void *element);

static const struct native_build *nm_b;
static nm_mosaic_fn nm_orig;

// mosaic and child are Phoenix's functions, or the test's stand-ins.
static void *nm_split(nm_mosaic_fn mosaic, nm_child_fn child, void *self, uint8_t *model, void *cx) {
    uintptr_t *items = (uintptr_t *)(model + NM_ITEMS), *count = (uintptr_t *)(model + NM_COUNT);
    uintptr_t *others = (uintptr_t *)(model + NM_OTHERS);
    uint8_t *no_notice = model + NM_NO_NOTICE;
    uintptr_t p = *items, n = *count, o = *others;
    uint8_t q = *no_notice;
    if (!p || n < 2 || n > NM_MOST) return mosaic(self, model, cx);
    void *column = NULL;
    for (uintptr_t i = 0; i < n; i++) {
        int last = i == n - 1;
        *items = p + i * NM_ITEM;
        *count = 1;
        *others = last ? o : 0;
        *no_notice = last ? q : 1;
        void *e = mosaic(self, model, cx);
        if (e) column = column ? child(column, e) : e;
    }
    *items = p;
    *count = n;
    *others = o;
    *no_notice = q;
    return column;
}

static void *nm_hook(void *self, uint8_t *model, void *cx) {
    if (!model || !native_on("NoMosaic")) return nm_orig(self, model, cx);
    return nm_split(nm_orig, (nm_child_fn)NATIVE_AT(nm_b, NM_CHILD), self, model, cx);
}

static void nm_install(const struct native_build *b) {
    nm_b = b;
    nm_orig = (nm_mosaic_fn)native_hook(b, NM_MOSAIC, (void *)nm_hook);
    LOG("NoMosaic: %s\n", nm_orig ? "hooked the media mosaic" : "couldn't hook");
    if (!nm_orig) fprintf(stderr, "[oncord] NoMosaic: couldn't hook the media mosaic, off\n");
}

NATIVE_PLUGIN(no_mosaic, "NoMosaic", NM_BUILDS, NM_NFN, NM_NDATA, nm_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&no_mosaic)
