// SPDX-License-Identifier: GPL-3.0-or-later
// Rows for native plugins in the user panel, right above the account row. How to use it:
// docs/native-plugins.md, "User panel rows".

// PANEL_ACCOUNT   account(&state, style, &args) -> the account row's node. The hook returns a
//                 column of our rows with that node last.
// PANEL_RENDER    UserPanelView::render(out, &self, window, cx): gives the view to notify and
//                 starts the tick
// PANEL_DISPATCH  the view's message handler. It panics on any type but UserPanelMsg, and our
//                 buttons send SystemMsg, so the hook takes those first.

// A plugin's callback fills its row when the panel is built and on every tick; the panel is drawn
// again only if the row differs.
#ifndef ONCORD_PANEL_H
#define ONCORD_PANEL_H

#include "chat_rows.h"
#include "redraw.h"

// The functions every user panel plugin lists, in this order.
enum {
    PANEL_RENDER,
    PANEL_ACCOUNT,
    PANEL_DISPATCH,
    PANEL_NOTIFY,
    PANEL_NODE_NEW,
    PANEL_NODE_ADD,
    PANEL_NODE_FLEX,
    PANEL_NODE_COL,
    PANEL_NODE_GAP,
    PANEL_MARGIN_LEFT,
    PANEL_TEXT_SET,
    PANEL_TEXT_HSLA,
    PANEL_BUTTON_NEW,
    PANEL_BUTTON_CLICK,
    PANEL_BUTTON_RENDER,
    PANEL_NFN,
    // Linux only: Poller::wait, for redraw.h's tick
    PANEL_WAIT = PANEL_NFN
};

#define PANEL_MAX_ROWS 4
#define PANEL_MAX_BUTTONS 6
#define PANEL_VIEW 0                 // redraw.h's slot for UserPanelView
#define PANEL_MSG 0x9000             // our buttons' messages: VIEW_MSG + PANEL_MSG + row * PANEL_MAX_BUTTONS + button

// What a row shows. The callback gets it zeroed; without text the row is hidden.
struct panel_row {
    char text[160];                          // one line, UTF-8 (panel_fit shortens)
    uint32_t rgba;                           // its colour, 0xRRGGBBAA; 0: the panel's
    int nbuttons;                            // up to PANEL_MAX_BUTTONS, after the text
    const char *label[PANEL_MAX_BUTTONS];    // a button's text (kept: give literals)
    const char *icon[PANEL_MAX_BUTTONS];     // or a Phoenix icon by name ("Play"), NULL: the label
    int small[PANEL_MAX_BUTTONS];            // 24 px instead of 32
    int on[PANEL_MAX_BUTTONS];               // a button that's switched on: green behind it
    void *(*draw)(size_t row, const struct panel_row *r, void *style);   // makes the row's node itself, or NULL
    uint64_t stamp;                          // with draw: changes when what it draws does
};
typedef void (*panel_fill_fn)(struct panel_row *row);
typedef void (*panel_click_fn)(int button);

struct panel_plugin {
    const char *name;
    panel_fill_fn fill;
    panel_click_fn click;
};
// One button left of the microphone, with a tooltip. With a narrow channel list it's in a thin row above your account.
struct panel_button {
    const char *icon;                        // a Phoenix icon by name; NULL: no button
    const char *tip;                         // kept: give a literal
    const char *text;                        // beside it in the row of its own: a literal too
    int off;                                 // in red, like the microphone while you're muted
    int small;                               // (panel.h's own) 24 px instead of 32
};
typedef void (*panel_button_fn)(struct panel_button *now);
static struct {
    const char *name;
    panel_button_fn fill;
    void (*click)(void);
    struct panel_button shown, own_row;      // what the last build drew: beside the microphone, and above
} pn_beside;
#define PANEL_BESIDE (PANEL_MAX_ROWS * PANEL_MAX_BUTTONS)   // its message, after the rows'
#define GREY_RED 3                                          // BUTTON_VARIANT: a red icon on grey

static struct panel_plugin pn_rows[PANEL_MAX_ROWS];
static size_t pn_nrows;
static struct panel_row pn_shown[PANEL_MAX_ROWS];   // what the last build drew
static int pn_state;                                 // 0 not hooked yet, 1 hooked, -1 failed
static int pn_buttons;                               // the message handler is hooked, so buttons work

typedef void *(*pn_node0_fn)(void);
typedef void *(*pn_node1_fn)(void *node);
typedef void *(*pn_node2_fn)(void *node, void *child);
typedef void *(*pn_nodef_fn)(void *node, float px);
typedef void *(*pn_button_new_fn)(void *out, const char *id, size_t id_len, void *label);
typedef void *(*pn_button_click_fn)(void *out, void *button, void *msg);
typedef void *(*pn_button_render_fn)(void *button, void *style);
typedef void *(*pn_render_fn)(void *out, void *self, void *window, void **cx);
typedef void *(*pn_account_fn)(void *state, void *style, void *args);
typedef void *(*pn_dispatch_fn)(void *a, void *b, void *handler, void **msg);
typedef void *(*pn_pair_fn)(uint32_t which, void *state, void *style, void *menu);
typedef void *(*pn_tip_fn)(void *node, void *text, uint32_t side, uintptr_t a, uint32_t b);
static pn_pair_fn pn_orig_pair;
static pn_tip_fn pn_tip;
static pn_node0_fn pn_new;
static pn_node1_fn pn_flex, pn_col;
static pn_node2_fn pn_add;
static pn_nodef_fn pn_gap, pn_margin_left;
static pn_button_new_fn pn_button_new;
static pn_button_click_fn pn_button_click;
static pn_button_render_fn pn_button_render;
static pn_render_fn pn_orig_render;
static pn_account_fn pn_orig_account;
static pn_dispatch_fn pn_orig_dispatch;

// For plugins

// Shortens src to at most `max` characters that fit in n bytes, ending in "…" if cut. Never cuts
// inside a character: Phoenix takes the text as valid UTF-8.
static void panel_fit(char *out, size_t n, const char *src, size_t max) {
    size_t i = 0, chars = 0;
    while (src[i] && chars < max) {
        size_t k = 1;
        while ((src[i + k] & 0xc0) == 0x80) k++;
        if (i + k + sizeof "\xe2\x80\xa6" > n) break;
        i += k;
        chars++;
    }
    if (!src[i]) {
        snprintf(out, n, "%s", src);
        return;
    }
    while (i && src[i - 1] == ' ') i--;   // "word…", not "word …"
    snprintf(out, n, "%.*s\xe2\x80\xa6", (int)i, src);
}

// Asks the plugin's Python half to run `command` ("!Name command" in native-requests.txt, for
// on_command)
static void panel_request(const char *name, const char *command) {
    FILE *f = fopen(requests_path, "a");
    if (!f) return;
    fprintf(f, "!%s\t%s\n", name, command);
    fclose(f);
}

// Building the rows

static void pn_fill(size_t i, struct panel_row *r) {
    memset(r, 0, sizeof *r);
    if (!native_on(pn_rows[i].name)) return;
    pn_rows[i].fill(r);
    r->text[sizeof r->text - 1] = 0;
    if (!r->text[0]) memset(r, 0, sizeof *r);
    if (r->nbuttons < 0) r->nbuttons = 0;
    if (r->nbuttons > PANEL_MAX_BUTTONS) r->nbuttons = PANEL_MAX_BUTTONS;
    if (!pn_buttons) r->nbuttons = 0;
}

static void *pn_button(size_t row, int k, const struct panel_row *r, void *style) {
    char id[48];
    snprintf(id, sizeof id, "oncord-panel-%zu-%d", row, k);
    const char *kid = kept(id);
    uint16_t icon = r->icon[k] ? icon_named(r->icon[k], 0xffff) : 0xffff;
    buf t, b, c;
    text(t, icon != 0xffff ? "" : kept(r->label[k] ? r->label[k] : "?"));
    CALL_OUT(pn_button_new, b, kid, strlen(kid), t);
    b[BUTTON_VARIANT] = icon != 0xffff ? BARE : GREY;
    b[BUTTON_SIZE] = icon != 0xffff && !r->small[k] ? MEDIUM : SMALL;
    if (icon != 0xffff) *(uint16_t *)(b + BUTTON_ONLY_ICON) = icon;   // a square: with BUTTON_ICON it is 100 px wide
    uint64_t msg[7] = {VIEW_MSG + PANEL_MSG + (uint64_t)(row * PANEL_MAX_BUTTONS + (size_t)k)};   // a SystemMsg's 0x38 bytes
    CALL_OUT(pn_button_click, c, b, msg);
    void *n = pn_button_render(c, style);
    if (!r->on[k] || !fits(B, BG) || !fits(B, ROUNDED)) return n;
    return cr_add(F(ROUNDED, U(BG, pn_new(), 0x1db95433), 8), n);
}

static void *pn_row_node(size_t row, const struct panel_row *r, void *style) {
    void *n = pn_margin_left(pn_gap(pn_flex(pn_new()), 6), 8);
    n = cr_add(n, cr_text_node(r->text, r->rgba));
    for (int k = 0; k < r->nbuttons; k++) n = cr_add(n, pn_button(row, k, r, style));
    return n;
}

// The button beside the microphone. Your name gets what the buttons leave, down to nothing. Of the panel's width
// Phoenix needs PN_TAKEN itself (the avatar, its own buttons, the margins). Ours is smaller before the name has less
// than PN_NAME, and moves to a thin row above before it has less than PN_NAME_SMALL. The channel list goes from 264
// (as Discord starts with) to 374 px and more.
#define PN_TAKEN 228
#define PN_NAME 72
#define PN_NAME_SMALL 56
#define PN_BESIDE (32 + 8)
#define PN_BESIDE_SMALL (24 + 4)
#define PN_BOUNDS_AT 0x2c08                  // window: x, y, width, height of the view being drawn
#define PN_SMALL_TEXT 15                     // TEXT_STYLE's
static float pn_width;                       // the panel's, at 100 %; 0: not known

static void pn_measure(const uint8_t *window) {
    float at_[4];
    pn_width = 0;
    if (!pn_beside.name || !mem_read(at_, window + PN_BOUNDS_AT, sizeof at_)) return;
    float zoom = ((rem_fn)at(REM))(1);
    if (!(zoom > 0) || !(at_[2] > 150 * zoom && at_[2] < 2000 * zoom && at_[3] > 0 && at_[3] < 800 * zoom)) return;
    pn_width = at_[2] / zoom;
}

static int pn_narrow(void) { return pn_width > 0 && pn_width < PN_TAKEN + PN_BESIDE_SMALL + PN_NAME_SMALL; }

// What the button shows beside the microphone (row 0) or in the row of its own (row 1); no icon: it isn't there
static void pn_beside_fill(struct panel_button *now, int row) {
    memset(now, 0, sizeof *now);
    if (!pn_beside.name || !native_on(pn_beside.name) || pn_narrow() != row) return;
    pn_beside.fill(now);
    now->small = row || pn_width < PN_TAKEN + PN_BESIDE + PN_NAME;
}

static void *pn_beside_button(const struct panel_button *now, void *style) {
    uint16_t icon = now->icon ? icon_named(now->icon, 0xffff) : 0xffff;
    if (icon == 0xffff || !now->tip) return NULL;
    buf t, b, c;
    text(t, now->tip);
    CALL_OUT(pn_button_new, b, "oncord-panel-beside", sizeof "oncord-panel-beside" - 1, t);
    b[BUTTON_VARIANT] = now->off ? GREY_RED : BARE;
    b[BUTTON_SIZE] = now->small ? SMALL : MEDIUM;
    *(uint16_t *)(b + BUTTON_ONLY_ICON) = icon;
    uint64_t msg[7] = {VIEW_MSG + PANEL_MSG + PANEL_BESIDE};
    CALL_OUT(pn_button_click, c, b, msg);
    void *button = pn_button_render(c, style);
    text(t, now->tip);
    button = pn_tip(button, t, 0, 0, 0);
    return fits(B, FLEX_NONE) ? ((node1_fn)at(FLEX_NONE))(button) : button;
}

static void *pn_centred(void *row) { return fits(B, ITEMS_CENTER) ? ((node1_fn)at(ITEMS_CENTER))(row) : row; }

static void *pn_beside_row(void *style) {
    void *button = pn_beside_button(&pn_beside.own_row, style);
    if (!button || !pn_beside.own_row.text) return NULL;
    void *words = cr_text_node(pn_beside.own_row.text, 0);
    if (words && have_looks()) words = ((text_style_fn)at(TEXT_STYLE))(words, PN_SMALL_TEXT);
    void *row = pn_centred(pn_margin_left(pn_gap(pn_flex(pn_new()), 6), 8));
    return cr_add(cr_add(row, button), words);
}

static void *pn_account_hook(void *state, void *style, void *args) {
    void *account = pn_orig_account(state, style, args);
    if (!account) return account;
    void *col = NULL;
    for (size_t i = 0; i < pn_nrows; i++) {
        pn_fill(i, &pn_shown[i]);
        if (!pn_shown[i].text[0]) continue;
        if (!col) col = pn_gap(pn_col(pn_flex(pn_new())), 4);
        void *own = pn_shown[i].draw ? pn_shown[i].draw(i, &pn_shown[i], style) : NULL;
        col = cr_add(col, own ? own : pn_row_node(i, &pn_shown[i], style));
    }
    pn_beside_fill(&pn_beside.own_row, 1);
    void *beside = pn_beside_row(style);
    // first in the panel it needs room above: an empty node and the gap
    if (beside) col = cr_add(col ? col : cr_add(pn_gap(pn_col(pn_flex(pn_new())), 4), pn_new()), beside);
    return col ? cr_add(col, account) : account;
}

static void *pn_pair_hook(uint32_t which, void *state, void *style, void *menu) {
    void *pair = pn_orig_pair(which, state, style, menu);
    if ((which & 1) || !pair) return pair;
    pn_beside_fill(&pn_beside.shown, 0);
    const struct panel_button *now = &pn_beside.shown;
    void *button = pn_beside_button(now, style);
    if (!button) return pair;
    void *row = pn_gap(pn_flex(pn_new()), (now->small ? 4 : 8) * ((rem_fn)at(REM))(1));   // 8 as the others have
    return cr_add(cr_add(pn_centred(row), button), pair);
}

// Each tick: redraw the panel if any row would look different.
static void pn_tick(void) {
    int changed = 0;
    for (size_t i = 0; i < pn_nrows; i++) {
        struct panel_row now;
        pn_fill(i, &now);
        changed |= memcmp(&now, &pn_shown[i], sizeof now) != 0;
    }
    if (pn_orig_pair) {
        struct panel_button now;
        pn_beside_fill(&now, 0);
        changed |= memcmp(&now, &pn_beside.shown, sizeof now) != 0;
        pn_beside_fill(&now, 1);
        changed |= memcmp(&now, &pn_beside.own_row, sizeof now) != 0;
    }
    if (changed) rd_redraw(PANEL_VIEW);
}

// The view

static void *pn_render(void *out, void *self, void *window, void **cx) {
    rd_view(PANEL_VIEW, cx);
    pn_measure(window);
    rd_start();
    return CALL_OUT(pn_orig_render, out, self, window, cx);
}

#if NATIVE_MAC
// arm64: the result goes where x8 says; the stub passes that to pn_render first
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_panel_render_thunk\n"
    "_oncord_panel_render_thunk:\n"        // render(out: x8, self: x0, window: x1, cx: x2)
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_panel_render\n");
void oncord_panel_render_thunk(void);
__attribute__((used, visibility("hidden"))) void *oncord_panel_render(void *out, void *self, void *window, void **cx) {
    return pn_render(out, self, window, cx);
}
#define PN_RENDER_DETOUR ((void *)oncord_panel_render_thunk)
#else
#define PN_RENDER_DETOUR ((void *)pn_render)
#endif

// One of our buttons: run its plugin's click and redraw. Anything else is Phoenix's.
static void *pn_dispatch_hook(void *a, void *b, void *handler, void **msg) {
    uint64_t *m = msg ? our_msg(msg) : NULL;
    uint32_t idx = m ? (uint32_t)m[0] - VIEW_MSG - PANEL_MSG : (uint32_t)-1;
    if (idx < PANEL_MAX_ROWS * PANEL_MAX_BUTTONS) {
        size_t row = idx / PANEL_MAX_BUTTONS;
        if (row < pn_nrows && native_on(pn_rows[row].name) && pn_rows[row].click) {
            LOG("panel: %s button %u\n", pn_rows[row].name, idx % PANEL_MAX_BUTTONS);
            pn_rows[row].click((int)(idx % PANEL_MAX_BUTTONS));
        }
        rd_redraw(PANEL_VIEW);
        return NULL;
    }
    if (idx == PANEL_BESIDE) {
        if (native_on(pn_beside.name)) pn_beside.click();
        rd_redraw(PANEL_VIEW);
        return NULL;
    }
    return pn_orig_dispatch(a, b, handler, msg);
}

// Joining

static int pn_install(const struct native_build *b) {
    cr_nodes(b, PANEL_NODE_NEW, PANEL_NODE_ADD, PANEL_TEXT_SET, PANEL_TEXT_HSLA);
    rd_set_notify(NATIVE_AT(b, PANEL_NOTIFY));
#if NATIVE_LINUX
    rd_set_wait(b, PANEL_WAIT);
#endif
    pn_new = (pn_node0_fn)NATIVE_AT(b, PANEL_NODE_NEW);
    pn_add = (pn_node2_fn)NATIVE_AT(b, PANEL_NODE_ADD);
    pn_flex = (pn_node1_fn)NATIVE_AT(b, PANEL_NODE_FLEX);
    pn_col = (pn_node1_fn)NATIVE_AT(b, PANEL_NODE_COL);
    pn_gap = (pn_nodef_fn)NATIVE_AT(b, PANEL_NODE_GAP);
    pn_margin_left = (pn_nodef_fn)NATIVE_AT(b, PANEL_MARGIN_LEFT);
    pn_button_new = (pn_button_new_fn)NATIVE_AT(b, PANEL_BUTTON_NEW);
    pn_button_click = (pn_button_click_fn)NATIVE_AT(b, PANEL_BUTTON_CLICK);
    pn_button_render = (pn_button_render_fn)NATIVE_AT(b, PANEL_BUTTON_RENDER);
    pn_orig_account = (pn_account_fn)native_hook(b, PANEL_ACCOUNT, (void *)pn_account_hook);
    if (!pn_orig_account) return -1;
    pn_orig_dispatch = (pn_dispatch_fn)native_hook(b, PANEL_DISPATCH, (void *)pn_dispatch_hook);
    pn_buttons = pn_orig_dispatch != NULL;
    pn_orig_render = (pn_render_fn)native_hook(b, PANEL_RENDER, PN_RENDER_DETOUR);
    rd_on_tick(pn_tick);
    LOG("panel: rows above the account row%s%s\n", pn_buttons ? "" : ", no buttons (handler not hooked)",
        pn_orig_render ? "" : ", redrawn only when Phoenix redraws (render not hooked)");
    return 0;
}

// Adds a plugin's row. Rows show top to bottom by name. 0 when in.
static int panel_add(const struct native_build *b, const char *name, panel_fill_fn fill, panel_click_fn click) {
    if (!pn_state) pn_state = pn_install(b) ? -1 : 1;
    if (pn_state < 0 || pn_nrows == PANEL_MAX_ROWS) return -1;
    size_t at = pn_nrows;
    while (at && strcmp(pn_rows[at - 1].name, name) > 0) {
        pn_rows[at] = pn_rows[at - 1];
        at--;
    }
    pn_rows[at] = (struct panel_plugin){name, fill, click};
    pn_nrows++;
    return 0;
}

// Puts a plugin's button left of the microphone (room for one). i_pair, i_tip: the plugin's own
// entries for these. 0 when in.
//   pair(which: 0 microphone, 1 headphones, state, style, &menu) -> node, a button and its arrow
//   tip(node, &text, 0, 0, 0) -> node, takes the text
// The plugin's table also needs GAT_BOUNDS: its bytes prove PN_BOUNDS_AT.
static int panel_beside(const struct native_build *b, int i_pair, int i_tip, const char *name, panel_button_fn fill, void (*click)(void)) {
    if (!pn_state) pn_state = pn_install(b) ? -1 : 1;
    if (pn_state < 0 || !pn_buttons || pn_orig_pair || !fits(B, REM)) return -1;
    pn_tip = (pn_tip_fn)NATIVE_AT(b, i_tip);
    pn_beside.name = name, pn_beside.fill = fill, pn_beside.click = click;
    pn_orig_pair = (pn_pair_fn)native_hook(b, i_pair, (void *)pn_pair_hook);
    return pn_orig_pair ? 0 : -1;
}

#endif
