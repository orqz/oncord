// SPDX-License-Identifier: GPL-3.0-or-later
// The place under the Home button in the server list, for native plugins. How to use it:
// docs/native-plugins.md, "Server list".

// The list has fixed heights: Phoenix asks RAIL_HEIGHT for each tile's and keeps the answers. Home
// is the first tile. Ours goes into the same tile, below the button, and Home's height grows by it.

// RAIL_RENDER  GuildRailView::render(out, &self, window, cx): the one function loading "rail-list".
//              When Home grows (Phoenix has a reason of its own, a tile dragged over it) it does this:
// RAIL_HEIGHT    height(index, &item, &folders, n, &open, _, u8, f32 more) -> f32, px at 100 %
// RAIL_SET       set(&self.sizes, index, &{u64 0, u32 height * 4, u16 0, u8 0})
// RAIL_STALE     stale(&self, &key): the tile called {2, SharedString} is drawn again
//              so the hook does the same before the render.
// RAIL_ITEM    item(out AnyElement, &self, index, _, _, _, window, cx): draws one tile; the one
//              function loading "rail-home"

// All five are hashed whole or to their end, for the offsets below. On arm64 out is x8.
#ifndef ONCORD_RAIL_H
#define ONCORD_RAIL_H

#include "boxes.h"
#include "redraw.h"

// The functions every plugin here lists first, in this order.
enum {
    RAIL_RENDER,
    RAIL_HEIGHT,
    RAIL_ITEM,
    RAIL_SET,
    RAIL_STALE,
    RAIL_TEXT_NEW,
    RAIL_TEXT_ANY,
    RAIL_STYLE,
    RAIL_NFN,
    RAIL_WAIT = RAIL_NFN
};   // Linux only, for redraw.h's tick

#define RAIL_VIEW 7            // redraw.h's slot
#define RAIL_MAX_LINES 4
#define RAIL_SIZES_AT 0x358    // in the view
#define RAIL_ITEMS_AT 0x380    // its tiles: pointer, number; 16 bytes each, the kind first (0: Home)

struct rail_line {
    // What the line needs now: its height in px at 100 % (0: nothing) and a number that changes with
    // what it shows. Called on every tick, so only read what's ready.
    float (*measure)(uint64_t *stamp);
    int (*build)(void *any, void **cx);   // makes it (bx_done(box, any)); 0: nothing
    int order;
};
static struct rail_line rl_lines[RAIL_MAX_LINES];
static size_t rl_nlines;
static struct {
    const uint8_t *view;
    float height;
    uint64_t stamp;
} rl_drawn, rl_asked;   // what Home was last drawn with, and what a redraw was asked for

// BetterFolders' second bar. While `folded`, the list draws every folder as a closed one.
#define RAIL_OPEN_AT 0x8a8     // in the view: the open folders, a HashSet (hashbrown); their number at +0x18
#define RAIL_OPEN_SIZE 0x30
static struct {
    int folded;
    int drawing;               // the list draws a tile, all folders closed
    int (*wanted)(void);       // what `folded` has to be now; NULL: no such bar
    void (*measure)(uint8_t *self, void **cx);   // draws the folders again and sets their heights (rl_resize)
    void (*beside)(void *out, uint8_t *self, void *window, void **cx);   // puts the bar beside the drawn list
} rl_bar;

typedef void *(*rl_render_fn)(void *out, uint8_t *self, void *window, void **cx);
typedef float (*rl_height_fn)(uint64_t i, const uint32_t *item, const void *folders, uint64_t n, const void *open,
    uint64_t f, uint8_t g, float more);
typedef void *(*rl_item_fn)(void *out, uint8_t *self, uint64_t i, uint32_t a, uint32_t b, void *c, void *window, void **cx);
typedef void (*rl_set_fn)(uint8_t *sizes, uint64_t i, const void *size);
typedef void (*rl_stale_fn)(uint8_t *self, const void *key);
static rl_render_fn rl_orig_render;
static rl_height_fn rl_orig_height;
static rl_item_fn rl_orig_item;
static rl_set_fn rl_set;
static rl_stale_fn rl_stale;

static float rl_measure(uint64_t *stamp) {
    float h = 0;
    *stamp = 0xcbf29ce484222325ull;
    for (size_t i = 0; i < rl_nlines; i++) {
        uint64_t s = 0;
        h += rl_lines[i].measure(&s);
        *stamp = (*stamp ^ s) * 0x100000001b3ull;
    }
    return h;
}

// Tile i is `height` px high at 100 %
static void rl_resize(uint8_t *self, uint64_t i, float height) {
    struct {
        uint64_t zero;
        uint32_t quarters, rest;
    } size = {0, (uint32_t)(height * 4 + .5f), 0};
    rl_set(self + RAIL_SIZES_AT, i, &size);
}

static float rl_height_hook(uint64_t i, const uint32_t *item, const void *folders, uint64_t n, const void *open,
    uint64_t f, uint8_t g, float more) {
    uint64_t none[RAIL_OPEN_SIZE / 8];
    if (open && rl_bar.folded) {
        memcpy(none, open, sizeof none);
        none[3] = 0;   // contains() stops at an empty one
        open = none;
    }
    float h = rl_orig_height(i, item, folders, n, open, f, g, more);
    return *item == 0 ? h + rl_drawn.height : h;
}

static void *rl_render_hook(void *out, uint8_t *self, void *window, void **cx) {
    rd_start();
    rd_view(RAIL_VIEW, cx);
    if (rl_bar.wanted && rl_bar.wanted() != rl_bar.folded) {
        rl_bar.folded = !rl_bar.folded;
        rl_bar.measure(self, cx);
    }
    uint64_t stamp, n;
    float h = rl_measure(&stamp);
    const uint32_t *items;
    memcpy(&items, self + RAIL_ITEMS_AT, 8);
    memcpy(&n, self + RAIL_ITEMS_AT + 8, 8);
    int same = rl_drawn.view == self && rl_drawn.height == h && rl_drawn.stamp == stamp;
    rl_drawn.view = self, rl_drawn.height = h, rl_drawn.stamp = stamp;
    if (!same && n && *items == 0) {
        struct {
            uint64_t kind, tag;
            const char *p;
            uint64_t len;
        } home = {2, 24, "home", 4};
        rl_resize(self, 0, rl_orig_height(0, items, NULL, 0, NULL, 0, 0, 0) + h);
        rl_stale(self, &home);
    }
    void *r = CALL_OUT(rl_orig_render, out, self, window, cx);
    if (rl_bar.beside) rl_bar.beside(out, self, window, cx);
    return r;
}

static void *rl_item_hook(void *out, uint8_t *self, uint64_t i, uint32_t a, uint32_t b, void *c, void *window, void **cx) {
    uint64_t nopen, none = 0;
    memcpy(&nopen, self + RAIL_OPEN_AT + 0x18, 8);
    if (rl_bar.folded) memcpy(self + RAIL_OPEN_AT + 0x18, &none, 8), rl_bar.drawing = 1;
    void *r = CALL_OUT(rl_orig_item, out, self, i, a, b, c, window, cx);
    if (rl_bar.drawing) memcpy(self + RAIL_OPEN_AT + 0x18, &nopen, 8), rl_bar.drawing = 0;
    const uint32_t *items;
    uint64_t n;
    memcpy(&items, self + RAIL_ITEMS_AT, 8);
    memcpy(&n, self + RAIL_ITEMS_AT + 8, 8);
    if (i >= n || items[4 * i] != 0 || rl_drawn.height <= 0) return r;
    bx_any lines[RAIL_MAX_LINES];
    size_t k = 0;
    for (size_t j = 0; j < rl_nlines; j++) k += rl_lines[j].build(lines[k], cx) != 0;
    bx_box column;
    if (!k || !bx_column(column, 0)) return r;
    bx_push(column, out);
    for (size_t j = 0; j < k; j++) bx_push(column, lines[j]);
    bx_done(column, out);
    return r;
}

static void rl_tick(void) {
    uint64_t stamp;
    float h = rl_measure(&stamp);
    if (!rl_drawn.view) return;
    static int asked;
    int other = rl_bar.wanted && rl_bar.wanted() != rl_bar.folded;
    if (other && !asked) rd_redraw(RAIL_VIEW);
    asked = other;
    if (h == rl_drawn.height && stamp == rl_drawn.stamp) {
        rl_asked = rl_drawn;
        return;
    }
    if (h == rl_asked.height && stamp == rl_asked.stamp) return;   // asked already: nothing draws a hidden list
    rl_asked.height = h, rl_asked.stamp = stamp;
    rd_redraw(RAIL_VIEW);
}

#if NATIVE_MAC
// x8, where the answer goes, becomes the first argument; the rest move up one register
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_rl_item_thunk\n"
    "_oncord_rl_item_thunk:\n"
    "    mov x7, x6\n"
    "    mov x6, x5\n"
    "    mov x5, x4\n"
    "    mov x4, x3\n"
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_rl_item\n"
    ".p2align 2\n"
    ".private_extern _oncord_rl_render_thunk\n"
    "_oncord_rl_render_thunk:\n"
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_rl_render\n");
void oncord_rl_item_thunk(void), oncord_rl_render_thunk(void);
__attribute__((used, visibility("hidden"))) void *oncord_rl_item(void *out, uint8_t *self, uint64_t i, uint32_t a,
    uint32_t b, void *c, void *window, void **cx) {
    return rl_item_hook(out, self, i, a, b, c, window, cx);
}
__attribute__((used, visibility("hidden"))) void *oncord_rl_render(void *out, uint8_t *self, void *window, void **cx) {
    return rl_render_hook(out, self, window, cx);
}
#define RL_ITEM_DETOUR ((void *)oncord_rl_item_thunk)
#define RL_RENDER_DETOUR ((void *)oncord_rl_render_thunk)
#else
#define RL_ITEM_DETOUR ((void *)rl_item_hook)
#define RL_RENDER_DETOUR ((void *)rl_render_hook)
#endif

// Hooks the list, once for all plugins here. wait: the plugin's row for RAIL_WAIT. 0 when it's hooked.
static int rail_use(const struct native_build *b, int wait) {
    static int state;   // 1: hooked, -1: couldn't
    (void)wait;
    if (state) return state > 0 ? 0 : -1;
    state = -1;
    if (!fits(B, APP_NOTIFY) || bx_use(b, RAIL_TEXT_NEW, RAIL_TEXT_ANY, RAIL_STYLE)) return -1;
    rl_set = (rl_set_fn)NATIVE_AT(b, RAIL_SET);
    rl_stale = (rl_stale_fn)NATIVE_AT(b, RAIL_STALE);
    rd_set_notify(at(APP_NOTIFY));
#if NATIVE_LINUX
    rd_set_wait(b, wait);
#endif
    // The render last: until it runs, Home keeps its height
    rl_orig_item = (rl_item_fn)native_hook(b, RAIL_ITEM, RL_ITEM_DETOUR);
    if (rl_orig_item) rl_orig_height = (rl_height_fn)native_hook(b, RAIL_HEIGHT, (void *)rl_height_hook);
    if (rl_orig_height) rl_orig_render = (rl_render_fn)native_hook(b, RAIL_RENDER, RL_RENDER_DETOUR);
    if (!rl_orig_render) return -1;
    rd_on_tick(rl_tick);
    state = 1;
    return 0;
}

// Adds a line under Home; lower orders are higher up. 0 when in.
static int rail_add(const struct native_build *b, int order, float (*measure)(uint64_t *), int (*build)(void *, void **)) {
    if (rail_use(b, RAIL_WAIT) || rl_nlines == RAIL_MAX_LINES) return -1;
    size_t i = rl_nlines++;
    for (; i && rl_lines[i - 1].order > order; i--) rl_lines[i] = rl_lines[i - 1];
    rl_lines[i] = (struct rail_line){measure, build, order};
    return 0;
}

#endif
