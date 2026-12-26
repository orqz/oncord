// SPDX-License-Identifier: GPL-3.0-or-later
// Boxes (boxes.h) inside a view that Phoenix builds from its own nodes (the user panel), and boxes
// that hear the mouse: docs/native-plugins.md, "Mouse".

// A node can hold a closure that draws it as an element, and a Div has lists of closures for the
// mouse. Both are fat pointers, so a table of ours in Rust's layout does: drop, size, align, then
// the three ways to call it. Rust frees what they point to, so Rust allocates it.
#ifndef ONCORD_MOUSE_H
#define ONCORD_MOUSE_H

#include "boxes.h"

#define MS_NODE_DRAW 0x1f8     // a node's rare fields: Option<Rc<dyn Fn(children, window, app) -> AnyElement>>
#define MS_LIST_DOWN 0x198     // Interactivity: Vec<Box<dyn Fn(&event, phase, &hitbox, window, app)>>
#define MS_LIST_UP 0x1b0
#define MS_LIST_MOVE 0x1e0
#define MS_BUTTON 0x10         // MouseDown and MouseUp: the button (u8); the position is at +0
#define MS_HELD 0x8            // MouseMove: the button that's held down (u8, 0xff none)
#define MS_LEFT 2              //   both: as CP_LEFT in chat_pane.h
#define MS_RIGHT_BUTTON 3
#define MS_BOUNDS 0x8          // Hitbox: its id, then x, y, width, height
#define MS_CURSOR 0x27d        // StyleRefinement: u8
#define MS_HAND 5              //   a hand

enum ms_kind {
    MS_DOWN,
    MS_MOVE,
    MS_UP,
    MS_RIGHT,  // on the box: only for ms_listen_both
};
struct ms_event {
    enum ms_kind kind;
    int over;       // the pointer is on the box, with nothing above it
    int held;
    float along;    // where across the box: 0 its left edge, 1 its right one
    void *window, *app;
};
typedef void (*ms_draw_fn)(bx_box box, int which);                  // starts `box` (bx_row, ...) and fills it
typedef void (*ms_hear_fn)(int which, const struct ms_event *e);

static void *(*ms_node_data)(void **node);
static uint8_t *(*ms_node_rare)(void *data);
static int (*ms_is_over)(uint64_t hitbox, const void *window);

// i_data, i_rare, i_over: SpotifyControls' SC_NODE_DATA, SC_NODE_RARE and SC_IS_OVER rows. After
// bx_use(). 0 when it can be used.
static int ms_use(const struct native_build *b, int i_data, int i_rare, int i_over) {
    if (!bx_text_new || !fits(B, RUST_ALLOC) || !b->fn[i_data].addr || !b->fn[i_rare].addr || !b->fn[i_over].addr) return -1;
    ms_node_data = (void *(*)(void **))NATIVE_AT(b, i_data);
    ms_node_rare = (uint8_t *(*)(void *))NATIVE_AT(b, i_rare);
    ms_is_over = (int (*)(uint64_t, const void *))NATIVE_AT(b, i_over);
    return 0;
}

struct ms_drawn {
    uint64_t strong, weak;
    ms_draw_fn draw;
    uint64_t which;
};

__attribute__((used, visibility("hidden"))) void *oncord_mouse_draw(void *out, const uint64_t *own, void *children, void *window, void *app) {
    (void)children, (void)window, (void)app;
    bx_box box;
    memset(box, 0, sizeof box);
    ((ms_draw_fn)(uintptr_t)own[0])(box, (int)own[1]);
    bx_done(box, out);
    return out;
}
#if NATIVE_MAC
// arm64: the element goes where x8 says
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_mouse_draw_thunk\n"
    "_oncord_mouse_draw_thunk:\n"        // (out: x8, own: x0, children: x1, window: x2, app: x3)
    "    mov x4, x3\n"
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_mouse_draw\n");
void oncord_mouse_draw_thunk(void);
#define MS_DRAW ((void *)oncord_mouse_draw_thunk)
#else
#define MS_DRAW ((void *)oncord_mouse_draw)
#endif

// `node`: new and without children. Phoenix calls draw later in the same frame. 0: the node stays
// empty.
static int ms_node(void *node, ms_draw_fn draw, int which) {
    static const void *table[6];
    struct ms_drawn *own = ((alloc_fn)at(RUST_ALLOC))(sizeof *own, 8);
    if (!own) return 0;
    table[1] = (void *)(uintptr_t)(sizeof *own - 16), table[2] = (void *)8;
    table[3] = table[4] = table[5] = MS_DRAW;
    *own = (struct ms_drawn){1, 1, draw, (uint64_t)which};
    const void *closure[2] = {own, table};
    memcpy(ms_node_rare(ms_node_data(&node)) + MS_NODE_DRAW, closure, sizeof closure);
    return 1;
}

struct ms_ear {
    ms_hear_fn hear;
    uint32_t which, kind, both;
};

// phase: 1 on the way down to the box under the pointer, 0 on the way up. Moves and the release
// count wherever they are, and what's above may keep them from the second.
static void ms_heard(const struct ms_ear *ear, const uint8_t *event, uint32_t phase, const uint8_t *hitbox, void *window, void *app) {
    if ((phase & 1) != (ear->kind != MS_DOWN)) return;
    uint64_t id;
    float pos[2], bounds[4];
    memcpy(&id, hitbox, sizeof id);
    memcpy(pos, event, sizeof pos);
    memcpy(bounds, hitbox + MS_BOUNDS, sizeof bounds);
    struct ms_event e = {.kind = (enum ms_kind)ear->kind, .over = ms_is_over(id, window) & 1, .window = window, .app = app};
    if (e.kind == MS_MOVE) e.held = event[MS_HELD] == MS_LEFT;
    else if (e.kind == MS_DOWN && ear->both && event[MS_BUTTON] == MS_RIGHT_BUTTON) e.kind = MS_RIGHT;
    else if (event[MS_BUTTON] != MS_LEFT) return;
    if ((e.kind == MS_DOWN || e.kind == MS_RIGHT) && !e.over) return;
    e.along = bounds[2] > 0 ? (pos[0] - bounds[0]) / bounds[2] : 0;
    e.along = e.along < 0 ? 0 : e.along > 1 ? 1
                                            : e.along;
    ear->hear((int)ear->which, &e);
}

// For a box that has no closures yet, before bx_done.
static void ms_listen_to(uint8_t *box, ms_hear_fn hear, int which, int both) {
    static const void *table[6];
    static const int list[] = {[MS_DOWN] = MS_LIST_DOWN, [MS_MOVE] = MS_LIST_MOVE, [MS_UP] = MS_LIST_UP};
    uint8_t *inter = *(uint8_t **)(box + 0x8);
    table[1] = (void *)sizeof(struct ms_ear), table[2] = (void *)8;
    table[3] = table[4] = table[5] = (void *)ms_heard;
    for (uint32_t k = 0; inter && k < sizeof list / sizeof *list; k++) {
        uint64_t v[3];   // capacity, pointer, length
        memcpy(v, inter + list[k], sizeof v);
        if (v[0] || v[2]) continue;
        struct ms_ear *ear = ((alloc_fn)at(RUST_ALLOC))(sizeof *ear, 8);
        const void **slot = ear ? ((alloc_fn)at(RUST_ALLOC))(2 * sizeof *slot, 8) : NULL;
        if (!slot) return;
        *ear = (struct ms_ear){hear, (uint32_t)which, k, (uint32_t)both};
        slot[0] = ear, slot[1] = table;
        v[0] = v[2] = 1, v[1] = (uint64_t)(uintptr_t)slot;
        memcpy(inter + list[k], v, sizeof v);
    }
}
static void ms_listen(uint8_t *box, ms_hear_fn hear, int which) { ms_listen_to(box, hear, which, 0); }
static __attribute__((unused)) void ms_listen_both(uint8_t *box, ms_hear_fn hear, int which) { ms_listen_to(box, hear, which, 1); }

#endif
