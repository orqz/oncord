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

// After the names

// MLR_ROW, MLR_ROW2  row(out, &props, &theme, app, _): draw a member's row, in two forms. No other
//                    function calls MLR_NAME. On arm64 out is x8.
// MLR_NAME           a step of both, tag(name's line, &tag) -> line: puts one more thing after the name
// MLR_NODE_NEW ...   for chat_rows.h: a row is made of the same nodes as a message

#define ML_MAX_MARKS 4
#define ML_ROW_GUILD 0x0    // in the props: an Option, u64 tag and id
#define ML_ROW_USER 0x278
#define ML_ROW_COLOUR 0x280 // the name's: an Option<Hsla>, u32 tag and four floats

// What a member's mark says now, 0: no mark. server is 0 in a group chat. Asked for every row that was
// drawn, twice a second, so only read what's ready.
typedef uint64_t (*ml_value_fn)(uint64_t server, uint64_t user);
typedef void *(*ml_draw_fn)(uint64_t value, void **cx);   // makes that mark (ml_icon). NULL: only make the row again
static struct ml_mark {
    ml_value_fn value;
    ml_draw_fn draw;
    int order;
} ml_marks[ML_MAX_MARKS];
static size_t ml_nmarks;
// The rows as last drawn, by user id; two that need the same place push each other out.
static struct ml_drawn {
    uint64_t server, user, marks;
} ml_drawn[512];
static struct {
    uint64_t server, user;
    void *app;
} ml_row;   // the row being drawn; UI thread only

typedef void *(*ml_row_fn)(void *out, const uint8_t *props, void *theme, void *app, void *more);
typedef uint8_t *(*ml_name_fn)(uint8_t *line, void *tag);
static ml_row_fn ml_orig_row[2];
static ml_name_fn ml_orig_name;
// Told of each row (0: MLR_ROW, 1: MLR_ROW2) before Phoenix reads its props, for ForceOwnerCrown: a function
// is hooked only once.
static void (*ml_before_row)(int k, uint8_t *props);
// IrcColors: another colour for this name? `coloured`: it has one from a role.
static int (*ml_name_colour)(uint64_t server, uint64_t user, int coloured, float hsla[4]);

static void *ml_row_any(int k, void *out, const uint8_t *props, void *theme, void *app, void *more) {
    uint64_t guild[2];
    rd_start();
    if (ml_before_row) ml_before_row(k, (uint8_t *)props);
    memcpy(guild, props + ML_ROW_GUILD, sizeof guild);
    memcpy(&ml_row.user, props + ML_ROW_USER, 8);
    ml_row.server = guild[0] == 1 ? guild[1] : 0;
    ml_row.app = app;
    struct {
        uint32_t tag;
        float hsla[4];
    } own, ours = {.tag = 1};
    memcpy(&own, props + ML_ROW_COLOUR, sizeof own);
    int recolour = ml_name_colour && own.tag <= 1 && ml_name_colour(ml_row.server, ml_row.user, own.tag != 0, ours.hsla);
    uint32_t chosen = recolour && cr_chosen_colour ? cr_chosen_colour(ml_row.user) : 0;   // EditUsers' goes first
    if (chosen) cr_hsla(chosen, ours.hsla);
    if (recolour) memcpy((uint8_t *)props + ML_ROW_COLOUR, &ours, sizeof ours);
    void *r = CALL_OUT(ml_orig_row[k], out, props, theme, app, more);
    if (recolour) memcpy((uint8_t *)props + ML_ROW_COLOUR, &own, sizeof own);
    ml_row.user = 0;
    return r;
}

// One of Phoenix's icons ("icons/ClockX.svg"). The line leaves room between things. px: at 100 %, Phoenix zooms it
static void *ml_icon(const char *path, uint32_t rgba, float px) {
    _Alignas(16) uint8_t svg[0x80];
    memset(svg, 0, sizeof svg);
#if NATIVE_MAC   // out in x8, the size in s0
    ((void *(*)(void *, const void *, const char *, size_t, float))oncord_sret)(svg, RAW(at(SVG_NEW_STR)), path, strlen(path), px);
#else
    ((svg_new_fn)at(SVG_NEW_STR))(svg, path, strlen(path), px);
#endif
    uint32_t some = 1;
    memcpy(svg + 0x8, &some, 4);   // its colour: u32 1, then 0xRRGGBBAA
    memcpy(svg + 0xc, &rgba, 4);
    return ((svg_child_fn)at(SVG_CHILD))(((node0_fn)at(NODE_NEW))(), svg);
}

static uint64_t ml_marks_of(uint64_t server, uint64_t user) {
    uint64_t all = 0;
    for (size_t i = 0; i < ml_nmarks; i++) all = (all ^ ml_marks[i].value(server, user)) * 0x100000001b3ull;
    return all;
}

static uint8_t *ml_name_hook(uint8_t *line, void *tag) {
    line = ml_orig_name(line, tag);
    if (!ml_row.user) return line;
    ml_drawn[cr_slot(ml_row.user, 511)] = (struct ml_drawn){ml_row.server, ml_row.user, ml_marks_of(ml_row.server, ml_row.user)};
    for (size_t i = 0; i < ml_nmarks; i++) {
        uint64_t value = ml_marks[i].value(ml_row.server, ml_row.user);
        if (value && ml_marks[i].draw) line = cr_add(line, ml_marks[i].draw(value, &ml_row.app));
    }
    return line;
}

// The rows ml_after_names() needs first in the plugin's table, in this order.
enum {
    MLR_ROW,
    MLR_ROW2,
    MLR_NAME,
    MLR_NODE_NEW,
    MLR_NODE_ADD,
    MLR_TEXT_SET,
    MLR_TEXT_HSLA,
    MLR_NFN,
    MLR_WAIT = MLR_NFN
};   // Linux only, for redraw.h's tick

// Phoenix keeps finished rows. It makes a member's again when it hears something new about them. When a
// mark changed and it didn't, the theme gets a new number, which makes all of them again (as QuickCSS).
static void ml_marks_tick(void) {
    int old = 0;
    if (!ml_row.app) return;   // no row drawn yet
    for (size_t i = 0; i < sizeof ml_drawn / sizeof *ml_drawn; i++) {
        struct ml_drawn *d = &ml_drawn[i];
        if (!d->user || d->server != ml_row.server) continue;   // another server's list is made anew when it opens
        uint64_t now = ml_marks_of(d->server, d->user);
        old |= now != d->marks;
        d->marks = now;   // asked for once: the row may have scrolled away
    }
    if (!old) return;
    ((uint32_t (*)(void *, void *))at(SYNC_THEMES))(NULL, ml_row.app);
    ((void (*)(void *))at(REFRESH))(ml_row.app);
    for (int i = 0; i < RD_MAX_VIEWS; i++) rd_redraw(i);   // wakes Phoenix
}

#if NATIVE_MAC
// As above
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_ml_row_thunk\n"
    "_oncord_ml_row_thunk:\n"
    "    mov x4, x3\n"
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_ml_row\n"
    ".p2align 2\n"
    ".private_extern _oncord_ml_row2_thunk\n"
    "_oncord_ml_row2_thunk:\n"
    "    mov x4, x3\n"
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_ml_row2\n");
void oncord_ml_row_thunk(void), oncord_ml_row2_thunk(void);
__attribute__((used, visibility("hidden"))) void *oncord_ml_row(void *out, const uint8_t *props, void *theme, void *app, void *more) {
    return ml_row_any(0, out, props, theme, app, more);
}
__attribute__((used, visibility("hidden"))) void *oncord_ml_row2(void *out, const uint8_t *props, void *theme, void *app, void *more) {
    return ml_row_any(1, out, props, theme, app, more);
}
#define ML_ROW_DETOUR ((void *)oncord_ml_row_thunk)
#define ML_ROW2_DETOUR ((void *)oncord_ml_row2_thunk)
#else
static void *ml_row_hook(void *out, const uint8_t *props, void *theme, void *app, void *more) { return ml_row_any(0, out, props, theme, app, more); }
static void *ml_row2_hook(void *out, const uint8_t *props, void *theme, void *app, void *more) { return ml_row_any(1, out, props, theme, app, more); }
#define ML_ROW_DETOUR ((void *)ml_row_hook)
#define ML_ROW2_DETOUR ((void *)ml_row2_hook)
#endif

// Adds a mark after the members' names; lower orders come first. 0 when in.
static int ml_after_names(const struct native_build *b, int order, ml_value_fn value, ml_draw_fn draw) {
    static int state;   // 1: hooked, -1: couldn't
    if (!state) {
        state = -1;
        static const int need[] = {APP_NOTIFY, SYNC_THEMES, REFRESH, THEME, NODE_NEW, SVG_NEW_STR, SVG_CHILD};
        for (size_t i = 0; i < sizeof need / sizeof *need; i++)
            if (!fits(B, need[i])) return -1;
        cr_nodes(b, MLR_NODE_NEW, MLR_NODE_ADD, MLR_TEXT_SET, MLR_TEXT_HSLA);
        rd_set_notify(at(APP_NOTIFY));
#if NATIVE_LINUX
        rd_set_wait(b, MLR_WAIT);
#endif
        ml_orig_row[0] = (ml_row_fn)native_hook(b, MLR_ROW, ML_ROW_DETOUR);
        if (ml_orig_row[0]) ml_orig_row[1] = (ml_row_fn)native_hook(b, MLR_ROW2, ML_ROW2_DETOUR);
        if (ml_orig_row[1]) ml_orig_name = (ml_name_fn)native_hook(b, MLR_NAME, (void *)ml_name_hook);
        if (!ml_orig_name) return -1;
        rd_on_tick(ml_marks_tick);
        state = 1;
    }
    if (state < 0 || ml_nmarks == ML_MAX_MARKS) return -1;
    size_t i = ml_nmarks++;
    for (; i && ml_marks[i - 1].order > order; i--) ml_marks[i] = ml_marks[i - 1];
    ml_marks[i] = (struct ml_mark){value, draw, order};
    return 0;
}

// Draws the list again. UI thread, from a tick.
static void ml_redraw(void) { rd_redraw(ML_VIEW); }

#endif
