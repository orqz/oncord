// SPDX-License-Identifier: GPL-3.0-or-later
// The place above the member list, for native plugins. How to use it: docs/native-plugins.md,
// "Member list".

// ML_ROUTE  route(out, server, channel, app): called by the list's render first. Two Options each
//           (u64 tag, id) go in, and {server, channel, thread} come out, a thread's channel its own.
// ML_TOP    top(out, &{tag, id}, window, cx) -> Option<AnyElement>: Phoenix's invitation to share
//           Nitro, between the list's heading and the list. Tag 1 is a server, 2 a group chat. Its
//           two calls are in the render; for a thread the render writes None instead. The patch
//           takes that way out, and the hook answers None for a thread nobody has anything for.
// Both load or do something no other function does: ML_TOP "member-list-gdm-referral", ML_ROUTE is
// the call before the render reads the client's state. On arm64 both answers go where x8 says.
#ifndef ONCORD_MEMBER_LIST_H
#define ONCORD_MEMBER_LIST_H

#include "boxes.h"

#define ML_VIEW 6         // redraw.h's slot: the view that draws the member list
#define ML_MAX_TOPS 4

// Where the list is: 0 for none
struct ml_place {
    uint64_t server, channel;
    int thread;   // channel is a thread
};
// Makes a line for above the list (bx_done(box, any)). Returns 1, or 0 for no line.
typedef int (*ml_top_fn)(void *any, const struct ml_place *place, void **cx);

static ml_top_fn ml_tops[ML_MAX_TOPS];
static size_t ml_ntops;
static struct ml_place ml_now;   // the list being drawn; UI thread only

typedef void *(*ml_route_fn)(uint64_t *out, uint64_t gtag, uint64_t guild, uint64_t ctag, uint64_t channel, void *app);
typedef void *(*ml_slot_fn)(uint64_t *out, uint64_t *props, void *window, void **cx);
static ml_route_fn ml_orig_route;
static ml_slot_fn ml_orig_slot;

static void *ml_route_hook(uint64_t *out, uint64_t gtag, uint64_t guild, uint64_t ctag, uint64_t channel, void *app) {
    void *r = CALL_OUT(ml_orig_route, out, gtag, guild, ctag, channel, app);
    ml_now = (struct ml_place){out[0] == 1 ? out[1] : 0, out[4] == 1 ? out[5] : out[2] == 1 ? out[3]
                                                                                            : 0,
        out[4] == 1};
    return r;
}

static void *ml_slot_hook(uint64_t *out, uint64_t *props, void *window, void **cx) {
    void *r = out;
    rd_start();
    bx_view(ML_VIEW, window, cx);
    if (ml_now.thread) out[0] = 0;
    else r = CALL_OUT(ml_orig_slot, out, props, window, cx);
    if (props[0] != 1 || !ml_now.server) return r;
    bx_any lines[ML_MAX_TOPS];
    size_t n = 0;
    for (size_t i = 0; i < ml_ntops; i++) n += ml_tops[i](lines[n], &ml_now, cx) != 0;
    bx_box column;
    if (!n || !bx_column(column, 0)) return r;
    for (size_t i = 0; i < n; i++) bx_push(column, lines[i]);
    if (out[0]) bx_push(column, out);
    bx_done(column, out);
    return r;
}

#if NATIVE_MAC
// x8, where the answer goes, becomes the first argument; the rest move up one register
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_ml_route_thunk\n"
    "_oncord_ml_route_thunk:\n"
    "    mov x5, x4\n"
    "    mov x4, x3\n"
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_ml_route\n"
    ".p2align 2\n"
    ".private_extern _oncord_ml_slot_thunk\n"
    "_oncord_ml_slot_thunk:\n"
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_ml_slot\n");
void oncord_ml_route_thunk(void), oncord_ml_slot_thunk(void);
__attribute__((used, visibility("hidden"))) void *oncord_ml_route(uint64_t *out, uint64_t gtag, uint64_t guild,
    uint64_t ctag, uint64_t channel, void *app) {
    return ml_route_hook(out, gtag, guild, ctag, channel, app);
}
__attribute__((used, visibility("hidden"))) void *oncord_ml_slot(uint64_t *out, uint64_t *props, void *window, void **cx) {
    return ml_slot_hook(out, props, window, cx);
}
#define ML_ROUTE_DETOUR ((void *)oncord_ml_route_thunk)
#define ML_SLOT_DETOUR ((void *)oncord_ml_slot_thunk)
#else
#define ML_ROUTE_DETOUR ((void *)ml_route_hook)
#define ML_SLOT_DETOUR ((void *)ml_slot_hook)
#endif

// Adds fn's line above the list. i_route, i_top: ML_ROUTE's and ML_TOP's rows in the plugin's
// table, which also has the patch. Call bx_use first. 0 when in.
static int ml_on_top(const struct native_build *b, int i_route, int i_top, ml_top_fn fn) {
    if (!ml_orig_slot) {
        ml_orig_route = (ml_route_fn)native_hook(b, i_route, ML_ROUTE_DETOUR);
        if (!ml_orig_route) return -1;
        ml_orig_slot = (ml_slot_fn)native_hook(b, i_top, ML_SLOT_DETOUR);
        if (!ml_orig_slot) return -1;
        if (native_patch_all(b)) LOG("member list: nothing above a thread's list (couldn't patch)\n");
    }
    if (ml_ntops == ML_MAX_TOPS) return -1;
    ml_tops[ml_ntops++] = fn;
    return 0;
}

// Draws the list again. UI thread, from a tick.
static void ml_redraw(void) { rd_redraw(ML_VIEW); }

#endif
