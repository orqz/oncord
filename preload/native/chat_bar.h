// SPDX-License-Identifier: GPL-3.0-or-later
// A plugin's icons in the chat bar, left of the gift. How to use it: docs/native-plugins.md, "Chat bar".

// Each of the chat bar's icons has a function (out: Option<AnyElement>, the bar's view, &params, window, cx).
// The gift's comes first and is called for every bar, also where there is no gift. We put ours and
// what it returned in one row, with the bar's own gap.

// Ours are Phoenix's Clickable, as its own are, inside a Div with one of its tooltips. By offset:
#ifndef ONCORD_CHAT_BAR_H
#define ONCORD_CHAT_BAR_H

#include "chat_rows.h"
#include "panel.h"
#include "redraw.h"

#define CB_MAX 8
#define CB_SIZE 32.0f           // a button, at 100 %
#define CB_GAP 8.0f
#define CB_RADIUS 8.0f
#define CB_ICON_20 5            // make_icon's size: 20 px, as the other icons here
#define CB_HOVER 0x280          // Option<StyleRefinement>: tag 2 is none. The button's own style is at 0
#define CB_STYLE_LEN 0x280
#define CB_CHILDREN 0x668
#define CB_CLICK 0x6b0          // Option<Rc<dyn Fn(&ClickEvent, &mut Window, &mut App)>>
// StyleRefinement (chat_rows.h has the others)
#define CB_S_RADII 0x130        // 4 x Option<AbsoluteLength>: tag 0 px
#define CB_S_BACKGROUND 0x150   // Option<Fill>, 0x48 bytes
#define CB_S_SIZE 0x1e8         // width, height
#define CB_S_POSITION 0x275     // u8: 0 is relative
#define CB_S_JUSTIFY 0x27c      // u8, as CR_S_ALIGN_ITEMS: 4 centre
// Div: its boxed Interactivity at 8, and in that:
#define CB_DIV_CHILDREN 0x40
#define CB_INTER_ID 0x3c8       // Option<ElementId>: 2 is a name, a SharedString at +8
#define CB_INTER_STYLE 0x448    // its StyleRefinement
#define CB_TIP_OPTIONS 0x108    // a tooltip's options: size, and the fields that aren't 0 in the default ones
#define CB_P_WRITE 0x24         // params, u8: you can write here (not in a read-only channel)
#define CB_P_NARROW 0x26        // u8: the bar is narrow
// Window: the focused element's id, two u32, the first 0 for none. In the checked bytes of CB_FOCUS.
#if NATIVE_LINUX
#define CB_WINDOW_FOCUS 0x4368
#else
#define CB_WINDOW_FOCUS 0x4348
#endif
// Theme colours the chat bar's own icons use, as offsets in the style
#define CB_T_TILE 0x698
#define CB_T_ICON 0x6b0
#define CB_T_ICON_ON 0x6ac

struct chat_button {
    const char *icon;      // one of Phoenix's icons, or ours (ui/svg.c)
    const char *tip;       // kept for good (keep() it if it's put together)
    int on;                // white on a tile, as while its popover is open
    int narrow;            // also in a narrow bar, where Phoenix leaves out GIFs and stickers
};
// The chat pane whose bar is drawn now, for a button that looks at its message box (draft.h). Only while
// `fill` runs.
static struct {
    const uint8_t *pane;
    void *app;
} cb_bar;
// Says how the button looks now. 0: no button. Runs each time the chat bar is drawn.
typedef int (*cb_fill_fn)(struct chat_button *b);
// `app`: the App. `pane`: the handle of the chat pane (32 bytes) whose bar was clicked.
typedef void (*cb_click_fn)(void *app, const uint8_t *pane);

typedef uint8_t cb_buf[0x800] __attribute__((aligned(16)));
typedef void *(*cb_part_fn)(void *out, void *self, uint8_t *params, void *window, void **cx);
typedef void *(*cb_new_fn)(void *out, const char *id, size_t len, const void *label);
typedef void *(*cb_tip_fn)(void *out, void *div, void *text, void *options);
typedef void (*cb_focus_fn)(void *window, const uint64_t *id, void *app);
static cb_part_fn cb_orig;
static cb_new_fn cb_new;
static into_any_fn cb_into_any;
static cb_tip_fn cb_tip;
static cb_focus_fn cb_focus;
static struct {
    const char *name;
    cb_fill_fn fill;
    cb_click_fn click;
} cb_buttons[CB_MAX];
static int cb_n;

// The bars drawn last, to draw again when a button changes (a thread beside its channel has its own)
#define CB_VIEWS 8
#define CB_HANDLE 32            // a view's handle: its id, a Weak for the whole app, its TypeId
static struct cb_view {
    void *app;
    uint8_t handle[CB_HANDLE] __attribute__((aligned(8)));
    unsigned long long drawn;
    uint64_t focus, before;     // what had the keyboard at the last draw, and before that
} cb_views[CB_VIEWS];
static int cb_note_view(void **cx) {   // cx: a gpui Context, {the App, the view's handle}. Its place.
    static unsigned long long clock;
    int k = 0;
    for (int i = 0; i < CB_VIEWS; i++) {
        if (cb_views[i].app && !memcmp(cb_views[i].handle, cx + 1, 8)) {
            k = i;
            break;
        }
        if (cb_views[i].drawn < cb_views[k].drawn) k = i;
    }
    if (!cb_views[k].app || memcmp(cb_views[k].handle, cx + 1, 8)) cb_views[k].focus = cb_views[k].before = 0;
    cb_views[k].app = cx[0], cb_views[k].drawn = ++clock;
    memcpy(cb_views[k].handle, cx + 1, CB_HANDLE);
    return k;
}
// A click on a button gives it the keyboard, so what you type next would be lost and Space would press
// it again. We note who has it at each draw and give it back after the click.
static uint64_t cb_focused(const void *window) {
    uint64_t id;
    memcpy(&id, (const uint8_t *)window + CB_WINDOW_FOCUS, 8);
    return (uint32_t)id ? id : 0;
}
static void cb_note_focus(struct cb_view *v, const void *window) {
    uint64_t now = cb_focused(window);
    if (now && now != v->focus) v->before = v->focus, v->focus = now;
}
static void cb_focus_back(struct cb_view *v, void *window, void *app) {
    cb_note_focus(v, window);
    if (!v->before) return;
    uint64_t id = v->before;
    v->focus = id, v->before = 0;
    cb_focus(window, &id, app);
}
static void cb_redraw(void) {
    for (int i = 0; i < CB_VIEWS; i++) {
        uint32_t id[2];
        memcpy(id, cb_views[i].handle, sizeof id);
        if (cb_views[i].app && rd_notify) rd_notify(cb_views[i].app, id[0], id[1]);
    }
}

// The click handlers: one Rc per button and bar, never freed (its count starts high and only our own
// references are given away)
struct cb_rc {
    uint64_t strong, weak, which;
};
static struct cb_rc cb_rcs[CB_VIEWS][CB_MAX];
static void cb_clicked(uint64_t *which, void *event, void *window, void *app) {
    (void)event;
    uint64_t view = *which / CB_MAX, button = *which % CB_MAX;
    if (view >= CB_VIEWS || button >= (uint64_t)cb_n) return;
    cb_focus_back(&cb_views[view], window, app);
    cb_buttons[button].click(app, cb_views[view].handle);
    cb_redraw();
}
static void *cb_vtable[6];      // drop (none), size, align, call_once, call_mut, call

struct cb_hsla {
    float h, s, l, a;
};
static struct cb_hsla cb_hsla(uint32_t rgba) {
    float r = (rgba >> 24 & 255) / 255.0f, g = (rgba >> 16 & 255) / 255.0f, b = (rgba >> 8 & 255) / 255.0f;
    float hi = r > g ? r : g, lo = r < g ? r : g;
    if (b > hi) hi = b;
    if (b < lo) lo = b;
    struct cb_hsla c = {0, 0, (hi + lo) / 2, (rgba & 255) / 255.0f};
    float d = hi - lo;
    if (d <= 0) return c;
    c.s = d / (c.l > 0.5f ? 2 - hi - lo : hi + lo);
    c.h = (hi == r ? (g - b) / d + (g < b ? 6 : 0) : hi == g ? (b - r) / d + 2
                                                             : (r - g) / d + 4) /
        6;
    return c;
}
static void cb_background(uint8_t *s, uint32_t rgba) {
    struct cb_hsla c = cb_hsla(rgba);
    memset(s + CB_S_BACKGROUND, 0, 0x48);
    memcpy(s + CB_S_BACKGROUND + 8, &c, sizeof c);
}

static void cb_str(uint8_t out[24], const char *s) {   // a SharedString of a text that stays
    size_t n = strlen(s);
    memset(out, 0, 24);
    out[0] = 24;
    memcpy(out + 8, &s, 8);
    memcpy(out + 16, &n, 8);
}

static uint8_t *cb_div(uint8_t *out) {   // a flex row; its Interactivity
    buf box;
    CALL_OUT((div_new_fn)at(DIV_NEW), box, (void *)(base + B->div_location));
    CALL_OUT((into_any_fn)at(DIV_FLEX), out, box);
    uint8_t *inter = *(uint8_t **)(out + 8);
    cr_put(*(uint8_t **)(inter + CB_INTER_STYLE), CR_S_SHRINK, 1, 0.0f);
    return inter;
}

// Puts `any` in a Div with a tooltip, as an AnyElement again.
static void cb_with_tip(uint8_t any[32], const char *id, const char *tip) {
    buf div, with;
    uint8_t text[24] __attribute__((aligned(8))), options[CB_TIP_OPTIONS] __attribute__((aligned(16))) = {0};
    uint8_t *inter = cb_div(div);
    inter[CB_INTER_ID] = 2;
    cb_str(inter + CB_INTER_ID + 8, id);
    ((push_fn)at(CHILDREN_PUSH))(div + CB_DIV_CHILDREN, any);
    options[0x38] = options[0xa8] = 2;
    options[0x40] = options[0x58] = 0xff;
    options[0x81] = 1;
    cb_str(text, tip);
    CALL_OUT(cb_tip, with, div, text, options);
    CALL_OUT((into_any_fn)at(DIV_INTO_ANY), any, with);
}

// One of our buttons as an AnyElement. `rc` and `vtable`: its click, an Rc<dyn Fn>.
static void cb_button(uint8_t any[32], const char *id, const struct chat_button *look, struct cb_rc *rc, void **vtable, uint8_t *style, void *app) {
    static cb_buf b;
    uint8_t text[24] __attribute__((aligned(8)));
    float zoom = ((rem_fn)at(REM))(1);
    uint32_t tile, colour;
    memcpy(&tile, style + CB_T_TILE, 4);
    memcpy(&colour, style + (look->on ? CB_T_ICON_ON : CB_T_ICON), 4);
    cb_str(text, look->tip);
    CALL_OUT(cb_new, b, id, strlen(id), text);
    memcpy(b + CB_HOVER, b, CB_STYLE_LEN);   // a fresh button's style: nothing set
    cb_background(b + CB_HOVER, tile);
    if (look->on) cb_background(b, tile);
    b[CR_S_DISPLAY] = 1;
    b[CR_S_ALIGN_ITEMS] = b[CB_S_JUSTIFY] = 4;
    b[CB_S_POSITION] = 0;
    cr_put(b, CB_S_SIZE, 0, CB_SIZE * zoom);
    cr_put(b, CB_S_SIZE + 8, 0, CB_SIZE * zoom);
    cr_put(b, CR_S_SHRINK, 1, 0.0f);
    for (int k = 0; k < 4; k++) cr_put(b, CB_S_RADII + 8 * (size_t)k, 0, CB_RADIUS * zoom);
    buf icon = {0}, drawn;
    make_icon(icon, icon_named(look->icon, 0), colour, CB_ICON_20);
    CALL_OUT((icon_render_fn)at(ICON_RENDER), drawn, icon, style, app);
    ((push_fn)at(CHILDREN_PUSH))(b + CB_CHILDREN, drawn);
    rc->strong++;
    void *click[2] = {&rc->strong, vtable};
    memcpy(b + CB_CLICK, click, sizeof click);
    CALL_OUT(cb_into_any, any, b);
    cb_with_tip(any, id, look->tip);
}

static int cb_shows(int i, struct chat_button *look, const uint8_t *params) {
    memset(look, 0, sizeof *look);
    if (!params[CB_P_WRITE] || !native_on(cb_buttons[i].name) || !cb_buttons[i].fill(look)) return 0;
    return look->icon && look->tip && (look->narrow || !params[CB_P_NARROW]);
}

// In a small window our buttons would leave no room to type. Of the bar's width Phoenix needs CB_TAKEN itself, less
// when it's narrow (it says so below about 450). Ours go one by one, from the last to the first, before there is less
// than CB_ROOM to type in. Those that stay in a narrow bar, and those that are on, go last.
#define CB_TAKEN 284
#define CB_TAKEN_NARROW 204
#define CB_ROOM 180

// How many buttons fit in a bar this wide. All of them if the width isn't known (0).
static int cb_fit(float width, int narrow) {
    if (width <= 0) return CB_MAX;
    float n = (width - (narrow ? CB_TAKEN_NARROW : CB_TAKEN) - CB_ROOM) / (CB_SIZE + CB_GAP);
    return n >= CB_MAX ? CB_MAX : n > 0 ? (int)n
                                        : 0;
}

// Leaves `room` of the buttons, but always those with `narrow`. Returns how many there are.
static int cb_choose(const struct chat_button *look, int *shown, int n, int room) {
    int in = 0;
    for (int turn = 0; turn < 3; turn++)
        for (int i = 0; i < n; i++) {
            int of = look[i].narrow ? 0 : look[i].on ? 1
                                                     : 2;
            if (!shown[i] || of != turn) continue;
            if (turn && in >= room) shown[i] = 0;
            else in++;
        }
    return in;
}

static void *cb_part(void *out, void *self, uint8_t *params, void *window, void **cx) {
    struct chat_button look[CB_MAX];
    int shown[CB_MAX];
    cb_bar.pane = self, cb_bar.app = cx ? cx[0] : NULL;
    for (int i = 0; i < cb_n; i++) {
        shown[i] = cb_shows(i, &look[i], params);
    }
    int n = cb_choose(look, shown, cb_n, cb_fit(rd_width(window), params[CB_P_NARROW]));
    cb_bar.pane = NULL, cb_bar.app = NULL;
    void *r = CALL_OUT(cb_orig, out, self, params, window, cx);
    if (!cx || !cx[0]) return r;
    rd_start();
    int view = cb_note_view(cx);
    cb_note_focus(&cb_views[view], window);
    if (!n) return r;
    uint8_t *style = theme_style(cx[0]);
    buf row;
    uint8_t any[32] __attribute__((aligned(16)));
    cr_put(*(uint8_t **)(cb_div(row) + CB_INTER_STYLE), CR_S_GAP, 0, CB_GAP * ((rem_fn)at(REM))(1));
    for (int i = 0; i < cb_n; i++) {
        if (!shown[i]) continue;
        cb_button(any, cb_buttons[i].name, &look[i], &cb_rcs[view][i], cb_vtable, style, cx[0]);
        ((push_fn)at(CHILDREN_PUSH))(row + CB_DIV_CHILDREN, any);
    }
    if (*(uint64_t *)out) {   // the gift
        memcpy(any, out, sizeof any);
        ((push_fn)at(CHILDREN_PUSH))(row + CB_DIV_CHILDREN, any);
    }
    CALL_OUT((into_any_fn)at(DIV_INTO_ANY), out, row);
    return r;
}

#if NATIVE_MAC
// arm64: `out` comes in x8; the stub makes it the first argument
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_cb_part_thunk\n"
    "_oncord_cb_part_thunk:\n"
    "    mov x4, x3\n"
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_cb_part\n");
void oncord_cb_part_thunk(void);
__attribute__((used, visibility("hidden"))) void *oncord_cb_part(void *out, void *self, uint8_t *params, void *window, void **cx) {
    return cb_part(out, self, params, window, cx);
}
#define CB_DETOUR ((void *)oncord_cb_part_thunk)
#else
#define CB_DETOUR ((void *)cb_part)
#endif

// What a button needs of oncord's own table and the plugin's (new, into_any, tip). 0 when it's all there.
static int cb_builders(const struct native_build *b, int i_new, int i_into_any, int i_tip) {
    static const int need[] = {DIV_NEW, DIV_FLEX, DIV_INTO_ANY, CHILDREN_PUSH, ICON_RENDER, THEME, REM, APP_NOTIFY};
    if (cb_new) return 0;
    for (size_t i = 0; i < sizeof need / sizeof *need; i++)
        if (!fits(B, need[i])) return -1;
    cb_vtable[1] = cb_vtable[2] = (void *)8;
    cb_vtable[3] = cb_vtable[4] = cb_vtable[5] = RAW(cb_clicked);
    for (int i = 0; i < CB_VIEWS * CB_MAX; i++) cb_rcs[i / CB_MAX][i % CB_MAX] = (struct cb_rc){1ull << 32, 1, (uint64_t)i};
    rd_set_notify(at(APP_NOTIFY));
    cb_into_any = (into_any_fn)NATIVE_AT(b, i_into_any);
    cb_tip = (cb_tip_fn)NATIVE_AT(b, i_tip);
    cb_new = (cb_new_fn)NATIVE_AT(b, i_new);
    return 0;
}

// The rows a plugin's table starts with
enum {
    CB_PART,       // the gift's function
    CB_NEW,        // Clickable::new(out, id, id_len, &SharedString label)
    CB_INTO_ANY,   // Clickable::into_any_element(out, clickable)
    CB_TIP,        // (out: Div, Div, &SharedString, &options) -> the Div with a tooltip
    CB_FOCUS,      // Window::focus(window, &the element's id, app)
    CB_BOUNDS,     // where the window gets RD_BOUNDS_AT (redraw.h). Never called
    CB_NFN,
    // Linux only: Poller::wait, for redraw.h's tick
    CB_WAIT = CB_NFN
};

// Adds a button for the plugin `name`. Call from install. `i_wait`: CB_WAIT if it has a tick, else -1.
// 0 when it's in.
static int cb_add(const struct native_build *b, const char *name, cb_fill_fn fill, cb_click_fn click, int i_wait) {
    if (cb_n == CB_MAX || cb_builders(b, CB_NEW, CB_INTO_ANY, CB_TIP)) return -1;
    if (!cb_orig) cb_orig = (cb_part_fn)native_hook(b, CB_PART, CB_DETOUR);
    if (!cb_orig) return -1;
    cb_focus = (cb_focus_fn)NATIVE_AT(b, CB_FOCUS);
#if NATIVE_LINUX
    if (i_wait >= 0) rd_set_wait(b, i_wait);
#else
    (void)i_wait;
#endif
    cb_buttons[cb_n].name = name, cb_buttons[cb_n].fill = fill, cb_buttons[cb_n].click = click;
    cb_n++;
    return 0;
}

// A button that is one of its plugin's switches. The click asks the proxy ("toggle", see
// plugin.py's on_command) and shows the new look at once; the state file then settles it.
struct cb_switch {
    const char *name, *key;
    int def;
    int wanted;                 // what the click asked for: 1 + the value, 0 none
    long long until;
    int seen;                   // the value at the last tick
};
#define CB_SETTLE_MS 3000
static int cb_switch_on(struct cb_switch *s) {
    int on = native_setting_on(s->name, s->key, s->def);
    if (s->wanted && (s->wanted - 1 == on || oncord_now_ms() > s->until)) s->wanted = 0;
    return s->wanted ? s->wanted - 1 : on;
}
static void cb_switch_click(struct cb_switch *s) {
    int on = !cb_switch_on(s);
    s->wanted = 1 + on;
    s->until = oncord_now_ms() + CB_SETTLE_MS;
    panel_request(s->name, on ? "on" : "off");
}
// On the tick: draws the bar again when the switch changed elsewhere.
static void cb_switch_tick(struct cb_switch *s) {
    int on = cb_switch_on(s);
    if (on != s->seen) s->seen = on, cb_redraw();
}

#endif
