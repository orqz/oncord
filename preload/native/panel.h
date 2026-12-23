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
    return col ? cr_add(col, account) : account;
}

// Each tick: redraw the panel if any row would look different.
static void pn_tick(void) {
    int changed = 0;
    for (size_t i = 0; i < pn_nrows; i++) {
        struct panel_row now;
        pn_fill(i, &now);
        changed |= memcmp(&now, &pn_shown[i], sizeof now) != 0;
    }
    if (changed) rd_redraw(PANEL_VIEW);
}

// The view

static void *pn_render(void *out, void *self, void *window, void **cx) {
    rd_view(PANEL_VIEW, cx);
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

#endif
