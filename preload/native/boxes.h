// SPDX-License-Identifier: GPL-3.0-or-later
// Boxes, texts and icons for places Phoenix builds from gpui elements (the member list, the server
// list), in Discord's colours and at its zoom. How to use it: docs/native-plugins.md, "Boxes".

// UI thread only. A bx_box is a gpui Div. Its boxed Interactivity is at +8, the StyleRefinement at
// +0x448 there, its children at +0x40, on every OS.
#ifndef ONCORD_BOXES_H
#define ONCORD_BOXES_H

#include "chat_rows.h"
#include "redraw.h"
#include "text_colour.h"

typedef uint8_t bx_box[0x400] __attribute__((aligned(16)));   // more than a Div (0x88) or a Text (0x328)
typedef uint8_t bx_any[32] __attribute__((aligned(16)));      // an AnyElement; its first word is never 0

// StyleRefinement's fields. bx_use() takes the row of its Debug, which has them all in its code.
enum {
    BX_BORDER_WIDTH = 0x110,   // four Option<AbsoluteLength>, as the paddings and margins: top, right, bottom, left
    BX_RADIUS = 0x130,         // four
    BX_BACKGROUND = 0x150,     // Option<Fill>: tag 0 (Solid), the Hsla at +8
    BX_PADDING = 0x198,
    BX_GAP = 0x1b8,            // between columns, between rows
    BX_SIZE = 0x1e8,           // width, height
    BX_MARGIN = 0x218,
    BX_BORDER_COLOUR = 0x250,  // Option<Hsla>: tag 1
    BX_WRAP = 0x276,           // u8: 1 wraps
    BX_DISPLAY = 0x277,        // u8: 1 flex
    BX_DIRECTION = 0x278,      // u8: 1 column
    BX_ALIGN = 0x279,          // u8: 4 centre
    BX_JUSTIFY = 0x27c,        // u8: 4 centre
    BX_CURSOR = 0x27d,         // u8: 5 a pointing hand
};
enum {
    BX_TOP,
    BX_RIGHT,
    BX_BOTTOM,
    BX_LEFT
};

typedef void *(*bx_text_new_fn)(void *out, uint32_t style, void *text, const void *location);
static bx_text_new_fn bx_text_new;   // NULL: nothing can be built
static into_any_fn bx_text_any;

// i_text, i_text_any, i_style: InAppNotices' TEXT_NEW, TEXT_INTO_ANY and STYLE_DEBUG rows, copied to
// the plugin's table. 0 when boxes can be built.
static int bx_use(const struct native_build *b, int i_text, int i_text_any, int i_style) {
    static const int need[] = {DIV_NEW, DIV_INTO_ANY, CHILDREN_PUSH, ICON_RENDER, THEME, REM, RUST_ALLOC};
    for (size_t i = 0; i < sizeof need / sizeof *need; i++)
        if (!fits(B, need[i])) return -1;
    if (!b->fn[i_style].addr) return -1;
    bx_text_any = (into_any_fn)NATIVE_AT(b, i_text_any);
    bx_text_new = (bx_text_new_fn)NATIVE_AT(b, i_text);
    return 0;
}

// redraw.h's rd_view() for a function that a view's render calls: the view being drawn is the last
// one in the window (CURRENT_VIEW reads it from there).
#define BX_VIEWS_AT 0x2e30   // Vec<entity id>: capacity, pointer, length
static void bx_view(int slot, const uint8_t *window, void **cx) {
    uint64_t v[3], view;
    if (!cx || !fits(B, CURRENT_VIEW) || !mem_read(v, window + BX_VIEWS_AT, sizeof v) || !v[2] || v[2] > v[0] || v[0] > 4096) return;
    if (!mem_read(&view, (const void *)(uintptr_t)(v[1] + 8 * (v[2] - 1)), sizeof view)) return;
    rd_views[slot].app = cx[0], rd_views[slot].lo = (uint32_t)view, rd_views[slot].hi = (uint32_t)(view >> 32);
}

// Lengths, in px at 100 %

static float bx_zoomed(float px) { return px * ((rem_fn)at(REM))(1); }

static void bx_len(uint8_t *style, int field, float px) {
    uint32_t tag = 0;
    px = bx_zoomed(px);
    memcpy(style + field, &tag, 4);
    memcpy(style + field + 4, &px, 4);
}
static void bx_side(uint8_t *style, int field, int side, float px) { bx_len(style, field + 8 * side, px); }
static void bx_sides(uint8_t *style, int field, float px) {
    for (int k = 0; k < 4; k++) bx_side(style, field, k, px);
}

// Colours

// The theme's colour called `token`, 0xRRGGBBAA, or `otherwise`. cx: what the render hook got.
static uint32_t bx_colour(void **cx, const char *token, uint32_t otherwise) {
    static int known;   // 1: the names are this build's, -1: they aren't
    static struct {
        const char *token;
        uint32_t at;
    } seen[16];
    static size_t nseen;
    if (!B->token_names || !B->ntokens || !cx || !*cx) return otherwise;
    const struct str *names = (const struct str *)(base + B->token_names);
    if (!known) {   // as QuickCSS checks them
        uint64_t h = 0xcbf29ce484222325ull;
        known = 1;
        for (uint32_t i = 0; i < B->ntokens && known > 0; i++) {
            if (names[i].n > 128) known = -1;
            for (size_t k = 0; k <= names[i].n && known > 0; k++)
                h = (h ^ (k < names[i].n ? (uint8_t)names[i].p[k] : '\n')) * 0x100000001b3ull;
        }
        if (h != B->tokens_fnv) known = -1;
    }
    if (known < 0) return otherwise;
    size_t s = 0;
    while (s < nseen && strcmp(seen[s].token, token)) s++;
    if (s == nseen) {
        uint32_t i = 0;
        while (i < B->ntokens && (names[i].n != strlen(token) || memcmp(names[i].p, token, names[i].n))) i++;
        if (i == B->ntokens || nseen == sizeof seen / sizeof *seen) return otherwise;
        seen[nseen].token = token, seen[nseen++].at = i;
    }
    const uint32_t *t = (const uint32_t *)theme_style(*cx);
    return t ? t[seen[s].at] : otherwise;
}

static void bx_fill(uint8_t *style, uint32_t rgba) {
    memset(style + BX_BACKGROUND, 0, 0x48);
    cr_hsla(rgba, (float *)(void *)(style + BX_BACKGROUND + 8));
}
static void bx_border(uint8_t *style, float px, uint32_t rgba) {
    uint32_t some = 1;
    bx_sides(style, BX_BORDER_WIDTH, px);
    memcpy(style + BX_BORDER_COLOUR, &some, 4);
    cr_hsla(rgba, (float *)(void *)(style + BX_BORDER_COLOUR + 4));
}

// Building. A box, text or icon that was added or finished is Phoenix's: don't use it again.

// An empty box. Returns its style, or NULL.
static uint8_t *bx_new(uint8_t *box) {
    CALL_OUT((div_new_fn)at(DIV_NEW), box, (void *)(base + B->div_location));
    uint8_t *inter = *(uint8_t **)(box + 0x8);
    return inter ? *(uint8_t **)(inter + 0x448) : NULL;
}

// A box whose children stand in a row, centred on its line, or in a column.
static uint8_t *bx_row(uint8_t *box, float gap) {
    uint8_t *s = bx_new(box);
    if (!s) return NULL;
    s[BX_DISPLAY] = 1, s[BX_DIRECTION] = 0, s[BX_ALIGN] = 4;
    bx_len(s, BX_GAP, gap);
    bx_len(s, BX_GAP + 8, gap);
    return s;
}
static uint8_t *bx_column(uint8_t *box, float gap) {
    uint8_t *s = bx_row(box, gap);
    if (s) s[BX_DIRECTION] = 1, s[BX_ALIGN] = 6;   // stretch
    return s;
}

static void bx_push(uint8_t *box, void *any) { ((push_fn)at(CHILDREN_PUSH))(box + 0x40, any); }
static void bx_done(uint8_t *box, void *any) { CALL_OUT((into_any_fn)at(DIV_INTO_ANY), any, box); }
static void bx_add(uint8_t *box, uint8_t *child) {
    bx_any any;
    bx_done(child, any);
    bx_push(box, any);
}

// Adds a text in one of Mana's styles (15: a description's, 3: a switch label's) and a colour.
static void bx_text(uint8_t *box, const char *s, uint32_t style, uint32_t rgba) {
    static bx_box t;
    uint8_t text[24] __attribute__((aligned(8)));
    smol_static(text, intern(s, strlen(s)));
    memset(t, 0, sizeof t);
    CALL_OUT(bx_text_new, t, style, text, (void *)(base + B->div_location));
    text_colour(t, rgba);
    bx_any any;
    CALL_OUT(bx_text_any, any, t);
    bx_push(box, any);
}

// Adds one of Phoenix's icons by name; size 0 tiny, 1, 2 about a name's height. Nothing if there's
// no such icon.
static void bx_icon(uint8_t *box, const char *name, uint32_t rgba, uint32_t size, void **cx) {
    uint16_t k = icon_named(name, 0xffff);
    if (k == 0xffff) return;
    static bx_box icon;
    bx_box any;
    memset(icon, 0, sizeof icon);
    memset(any, 0, sizeof any);
    make_icon(icon, k, rgba, size);
    CALL_OUT((icon_render_fn)at(ICON_RENDER), any, icon, theme_style(*cx), *cx);
    bx_push(box, any);
}

// Clicks

// The Interactivity's click listeners are a Vec<Rc<dyn Fn(&ClickEvent, &mut Window, &mut App)>>
// (Phoenix fills it for the server list's tiles). They're only called when the element has an
// ElementId, an Option of 0x28 bytes (first byte 0xff: none; 2: a name, a SharedString at +8).
#define BX_CLICKS_AT 0x2e8
#define BX_ID_AT 0x3c8

typedef void (*bx_click_fn)(void);
struct bx_listener {
    uint64_t strong, weak;
    bx_click_fn fn;
};
static void bx_clicked(const bx_click_fn *fn, const void *event, void *window, void *app) {
    (void)event, (void)window, (void)app;
    (*fn)();
}

// dyn Fn vtable: drop (none needed), size, align, call_once, call_mut, call
static const struct {
    void *drop;
    size_t size, align;
    void *call_once, *call_mut, *call;
} BX_LISTENER = {NULL, sizeof(bx_click_fn), _Alignof(bx_click_fn), (void *)bx_clicked, (void *)bx_clicked, (void *)bx_clicked};

// Calls fn on a click on the box, which shows a hand. id: a literal, its own in the window.
static void bx_click(uint8_t *box, const char *id, bx_click_fn fn) {
    uint8_t *inter = *(uint8_t **)(box + 0x8), *style = inter ? *(uint8_t **)(inter + 0x448) : NULL;
    uint64_t now[3];
    if (!style) return;
    memcpy(now, inter + BX_CLICKS_AT, sizeof now);
    if (now[0] || now[1] != 8 || now[2] || inter[BX_ID_AT] != 0xff) return;   // not a new element
    // From Rust's allocator, which frees them
    struct bx_listener *rc = ((alloc_fn)at(RUST_ALLOC))(sizeof *rc, _Alignof(struct bx_listener));
    const void **entry = ((alloc_fn)at(RUST_ALLOC))(2 * sizeof *entry, _Alignof(void *));
    if (!rc || !entry) return;
    *rc = (struct bx_listener){1, 1, fn};
    entry[0] = rc, entry[1] = &BX_LISTENER;
    uint64_t one[3] = {1, (uint64_t)(uintptr_t)entry, 1};
    memcpy(inter + BX_CLICKS_AT, one, sizeof one);
    inter[BX_ID_AT] = 2;
    smol_static(inter + BX_ID_AT + 8, intern(id, strlen(id)));
    style[BX_CURSOR] = 5;
}

#endif
