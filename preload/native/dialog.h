// SPDX-License-Identifier: GPL-3.0-or-later
// A dialog of ours in Discord's style, over the main window: a title, a picture, facts and buttons. How to
// use it: docs/native-plugins.md, "Dialogs".

// Python writes what it shows to native-dialog.txt (core/dialogs.py). It's drawn at the end of the
// workspace's overlay list (overlay.h): a dimmed Div that takes the mouse, and the box on top of it, both
// with nodes of ours inside (node_host.h). The X, a click beside the box and Escape close it.
#ifndef ONCORD_DIALOG_H
#define ONCORD_DIALOG_H

#include "chat_pane.h"   // Escape: its rows come first in the table
#include "overlay.h"
#include "panel.h"
#include "node_host.h"
#include "boxes.h"

enum {
    DL_OVERLAYS = CP_NFN,   // overlay.h
    DL_TO_ANY,              // node_host.h
    DL_CALL,
    DL_NOTIFY,
    DL_STYLE,               // node -> &mut StyleRefinement
    DL_DEALLOC,             // __rust_dealloc(ptr, size, align)
    DL_NFN,
    DL_WAIT = DL_NFN        // Linux only: Poller::wait, for redraw.h's tick
};

#include "dialog.addr.h"

#define DL_VIEW 11            // redraw.h's slot: the workspace
#define DL_MSG 0xb000         // our buttons: VIEW_MSG + DL_MSG + button
#define DL_CLOSE 63
#define DL_BESIDE 62          // a click beside the box
#define DL_ROWS 0x100          // the rows' buttons come after this
#define DL_MAX_PLUGINS 12
#define DL_MAX_FIELDS 24
#define DL_MAX_BUTTONS 4
#define DL_MAX_ROWS 25
#define DL_ROW_CHARS 1000     // of a row's text
#define DL_WIDTH 480
#define DL_ROWS_WIDTH 540
#define DL_ROWS_HEIGHT 0.88f  // at most, of the window's
#define DL_PICTURE 400        // px even when zoomed, so the dialog fits in a small window

// In a Div: the boxed Interactivity, there its StyleRefinement and "nothing behind this gets the mouse"
#define DL_DIV_INTER 0x8
#define DL_INTER_STYLE 0x448
#define DL_INTER_BLOCKS 0x4ef
#define DL_DIV_CHILDREN 0x40
// In a StyleRefinement: Option<Length>s are a u32 tag (0 px, 2 a fraction) and an f32
#define DL_S_OPACITY 0x100    // Option<f32>
#define DL_S_BACKGROUND 0x150 // Option<Fill>: 0x48 bytes, tag 0, the Hsla at +8
#define DL_S_INSET 0x1c8      // top, right, bottom, left
#define DL_S_SIZE 0x1e8       // width, height
#define DL_S_MIN_SIZE 0x1f8
#define DL_S_MAX_SIZE 0x208
#define DL_S_OVERFLOW 0x270   // Option<Overflow>, u8: across, down; 2 hidden, 3 scrolls
#define DL_S_POSITION 0x275   // u8: 1 absolute
#define DL_S_JUSTIFY 0x27c    // u8

struct dl_data {
    struct nf_data file;
    const char *serial, *plugin, *title, *sub, *icon, *picture;
    int height;   // the picture's, in % of its width
    int once;     // a question: any button closes it
    size_t nfields, nbuttons, nrows;
    const char *place;   // the rows keep their scroll position while this stays the same
    struct dl_row {
        const char *picture, *name, *second, *text, *command, *label;   // command, label: its button
    } row[DL_MAX_ROWS];
    struct {
        const char *label, *value;
    } field[DL_MAX_FIELDS], button[DL_MAX_BUTTONS];   // a button's value: its command
};

static struct nf_data *dl_parse(FILE *f, const struct nf_data *was) {
    (void)was;
    struct dl_data *d = calloc(1, sizeof *d);
    if (!d) return NULL;
    d->serial = d->plugin = d->title = d->sub = d->icon = d->picture = d->place = "";
    char *line = NULL;
    size_t cap = 0;
    ssize_t n;
    while ((n = getline(&line, &cap, f)) > 0) {
        while (n && (line[n - 1] == '\n' || line[n - 1] == '\r')) line[--n] = 0;
        if (!strncmp(line, "row\t", 4) && d->nrows < DL_MAX_ROWS) {
            char *part[6], *p = line + 4;
            for (int i = 0; i < 6; i++) {
                part[i] = p ? p : "";
                if (p && (p = strchr(p, '\t'))) *p++ = 0;
            }
            d->row[d->nrows++] = (struct dl_row){keep(part[0]), keep(part[1]), keep(part[2]), keep(part[3]), keep(part[4]), keep(part[5])};
            continue;
        }
        char *a = strchr(line, '\t'), *b = a ? strchr(a + 1, '\t') : NULL;
        if (!a) continue;
        *a++ = 0;
        if (b) *b++ = 0;
        const char *first = keep(a), *second = b ? keep(b) : "";
        if (!strcmp(line, "dialog")) d->serial = first, d->plugin = second;
        else if (!strcmp(line, "title")) d->title = first, d->sub = second;
        else if (!strcmp(line, "icon")) d->icon = first;
        else if (!strcmp(line, "once")) d->once = 1;
        else if (!strcmp(line, "picture")) d->picture = first, d->height = atoi(second);
        else if (!strcmp(line, "place")) d->place = first;
        else if (!strcmp(line, "field") && d->nfields < DL_MAX_FIELDS) {
            d->field[d->nfields].label = first;
            d->field[d->nfields++].value = second;
        } else if (!strcmp(line, "button") && d->nbuttons < DL_MAX_BUTTONS) {
            d->button[d->nbuttons].label = first;
            d->button[d->nbuttons++].value = second;
        }
    }
    free(line);
    return &d->file;
}

static const struct native_build *dl_b;
static char dl_path[512], dl_active[512];
static struct nf_file dl_file = {.parse = dl_parse, .path = dl_path};
static const char *dl_plugins[DL_MAX_PLUGINS];
static size_t dl_n;
static int dl_state;                 // 0 not hooked yet, 1 hooked, -1 failed
static const char *dl_seen;          // the last dialog that was shown or was there at the start (keep()'s)
static struct dl_data dl_now;        // the open one
static int dl_open;

static void dl_close(void) {
    dl_open = 0;
    cp_close_popovers(NULL);
    rd_redraw(DL_VIEW);
}

static void dl_tick(void) {
    nf_enter();
    const struct dl_data *d = (const struct dl_data *)nf_get(&dl_file);
    if (d && d->serial != dl_seen) {
        int known = 0;
        for (size_t i = 0; i < dl_n; i++) known |= !strcmp(dl_plugins[i], d->plugin);
        dl_seen = d->serial;
        if (known && native_on(d->plugin)) {
            dl_now = *d;
            dl_open = 1;
            LOG("dialog: %s\n", d->plugin);
        }
    }
    nf_leave();
    if (dl_open && !native_on(dl_now.plugin)) dl_open = 0;
    if (!dl_open) cp_close_popovers(NULL);
    static int was;
    static const char *drawn;
    if (was != dl_open || (dl_open && drawn != dl_now.serial)) rd_redraw(DL_VIEW);
    was = dl_open, drawn = dl_now.serial;
}

// Drawing

static int dl_can_draw(void) {
    static int can = -1;
    static const int need[] = {NODE_NEW, NODE_ADD, NODE_FLEX, NODE_COL, NODE_GAP, BG, PAD, ROUNDED, SIZE, JUSTIFY_CENTER, ITEMS_CENTER,
        FLEX_1, FLEX_NONE, FLEX_WRAP, MIN_W, OVERFLOW_HIDDEN, TEXT_STYLE, TEXT_COLOR, TEXT_SET, NODE_IMAGE, NODE_PUSH, REM,
        BUTTON_NEW, BUTTON_CLICK, BUTTON_RENDER, NODE_ID, THEME, RUST_ALLOC, DIV_NEW, DIV_INTO_ANY, CHILDREN_PUSH};
    if (can < 0) {
        can = cr_node_style != NULL;
        for (size_t i = 0; i < sizeof need / sizeof *need; i++) can &= fits(B, need[i]);
    }
    return can;
}

// The theme's colour for a dialog, or Discord's dark one if this build's names aren't the ones it should have.
static uint32_t dl_surface(void *style) {
    static long token = -2;
    static const char want[] = "modal-background";
    if (token == -2) {
        token = -1;
        const struct str *names = B->token_names ? (const struct str *)(base + B->token_names) : NULL;
        uint64_t h = 0xcbf29ce484222325ull;
        long found = -1;
        for (uint32_t i = 0; names && i < B->ntokens; i++) {
            if (names[i].n > 128) return 0x242429ff;
            for (size_t k = 0; k <= names[i].n; k++)
                h = (h ^ (k < names[i].n ? (uint8_t)names[i].p[k] : '\n')) * 0x100000001b3ull;
            if (names[i].n == sizeof want - 1 && !memcmp(names[i].p, want, sizeof want - 1)) found = i;
        }
        if (names && h == B->tokens_fnv) token = found;
    }
    return token >= 0 ? ((uint32_t *)style)[token] | 0xff : 0x242429ff;
}

static void *dl_text(const char *s, size_t max, int text_style, uint32_t rgba) {
    static char fit[DL_ROW_CHARS * 4 + 8];
    buf t;
    panel_fit(fit, sizeof fit, s, max);
    text(t, kept(fit));
    void *n = ((text_style_fn)at(TEXT_STYLE))(NEW(), (uint16_t)text_style);
    return ((text_set_fn)at(TEXT_SET))(((text_color_fn)at(TEXT_COLOR))(n, rgba), t);
}

// A picture that isn't square: view_picture's leaf with another height. Phoenix fills the frame with it,
// and zooms these sizes itself.
#define DL_LEAF_HEIGHT 0x8c
static void *dl_picture(const char *address, float width, float height) {
    static uint8_t leaf[0xc0] __attribute__((aligned(16)));
    uint8_t url[24] __attribute__((aligned(8)));
    memset(leaf, 0, sizeof leaf);
    smol_static(url, (struct rstr){address, strlen(address)});
#if NATIVE_MAC
    typedef struct {
        uint8_t b[0xa8];
    } leaf_t;
    *(leaf_t *)leaf = ((leaf_t (*)(void *, float, uint32_t))at(NODE_IMAGE))(url, width, 0);
#else
    ((void *(*)(void *, void *, float, uint32_t))at(NODE_IMAGE))(leaf, url, width, 0);
#endif
    memcpy(leaf + DL_LEAF_HEIGHT, &height, sizeof height);
    leaf[IMAGE_MOVES] = 1;
    return DO(FLEX_NONE, ((void *(*)(void *, void *))at(NODE_PUSH))(NEW(), leaf));
}

static void *dl_button_sized(uint8_t size, unsigned item, const char *id, const char *label, uint8_t variant, uint16_t icon, void *style) {
    buf t, b, c;
    text(t, label);
    CALL_OUT((button_new_fn)at(BUTTON_NEW), b, id, strlen(id), t);
    b[BUTTON_SIZE] = size;
    b[BUTTON_VARIANT] = variant;
    if (icon != 0xffff) *(uint16_t *)(b + BUTTON_ONLY_ICON) = icon;
    uint64_t msg[7] = {VIEW_MSG + DL_MSG + item};   // a SystemMsg's 0x38 bytes
    CALL_OUT((button_click_fn)at(BUTTON_CLICK), c, b, msg);
    return ((node_id_fn)at(NODE_ID))(((button_render_fn)at(BUTTON_RENDER))(c, style), id, strlen(id));
}
static void *dl_button(unsigned item, const char *id, const char *label, uint8_t variant, uint16_t icon, void *style) {
    return dl_button_sized(MEDIUM, item, id, label, variant, icon, style);
}

static void *dl_head(const struct dl_data *d, void *style) {
    uint32_t strong = *(uint32_t *)((uint8_t *)style + STYLE_TITLE), faint = (strong & ~0xffu) | 0xb0;
    void *head = DO(ITEMS_CENTER, GAP(ROW(NEW()), ZOOMED(12)));
    void *icon = d->icon[0] ? view_picture(d->icon, 48, 1) : NULL;
    if (icon) head = ADD_FIXED(head, DO(FLEX_NONE, DO(OVERFLOW_HIDDEN, F(ROUNDED, icon, ZOOMED(12)))));
    void *words = ADD(GAP(COL(NEW()), ZOOMED(2)), dl_text(d->title, 60, 5, strong));
    if (d->sub[0]) words = ADD(words, dl_text(d->sub, 240, 15, faint));
    head = ADD(head, F(MIN_W, DO(OVERFLOW_HIDDEN, DO(FLEX_1, words)), 0));
    return ADD_FIXED(head, DO(FLEX_NONE, dl_button(DL_CLOSE, "oncord-dialog-x", "", BARE, icon_named("XSmall", 0xffff), style)));
}

static void *dl_foot(const struct dl_data *d, void *style) {
    static const char *const ids[DL_MAX_BUTTONS] = {"oncord-dialog-0", "oncord-dialog-1", "oncord-dialog-2", "oncord-dialog-3"};
    void *row = GAP(DO(FLEX_WRAP, ROW(NEW())), ZOOMED(8));
    for (size_t i = 0; i < d->nbuttons; i++)
        row = ADD_FIXED(row, DO(FLEX_NONE, dl_button((unsigned)i, ids[i], d->button[i].label, i ? GREY : BLUE, 0xffff, style)));
    return row;
}

static void *dl_box(const struct dl_data *d, void *style) {
    uint32_t strong = *(uint32_t *)((uint8_t *)style + STYLE_TITLE), faint = (strong & ~0xffu) | 0xb0;
    int side = d->picture[0] ? DL_PICTURE : 0;
    void *box = ADD(GAP(COL(NEW()), ZOOMED(20)), dl_head(d, style));

    if (side) {
        int height = d->height > 0 && d->height <= 100 ? d->height : 100;
        void *p = dl_picture(d->picture, (float)side / ZOOMED(1), (float)(side * height) / 100 / ZOOMED(1));
        box = ADD(box, DO(OVERFLOW_HIDDEN, F(ROUNDED, p, ZOOMED(8))));
    }
    if (d->nfields) {
        void *grid = GAP(COL(NEW()), ZOOMED(16));
        for (size_t i = 0; i < d->nfields; i += 2) {
            void *row = GAP(ROW(NEW()), ZOOMED(16));
            for (size_t k = i; k < i + 2; k++) {
                void *cell = GAP(COL(NEW()), ZOOMED(4));
                if (k < d->nfields)
                    cell = ADD(ADD(cell, dl_text(d->field[k].label, 40, 12, faint)), dl_text(d->field[k].value, 80, 3, strong));
                row = ADD(row, F(MIN_W, DO(FLEX_1, cell), 0));
            }
            grid = ADD(grid, row);
        }
        box = ADD(box, grid);
    }
    if (d->nbuttons) box = ADD(box, dl_foot(d, style));
    box = F(PAD, F(ROUNDED, U(BG, box, dl_surface(style)), ZOOMED(12)), ZOOMED(24));
    cr_put(cr_node_style(&box), DL_S_SIZE, 0, side ? (float)side + ZOOMED(48) : ZOOMED(DL_WIDTH));
    return box;
}

static void dl_clicked(uint32_t button) {
    uint32_t i = button - DL_MSG;
    if (!dl_open || cp_not_real) return;
    if (i == DL_CLOSE || i == DL_BESIDE) dl_close();
    else if (i >= DL_ROWS && i - DL_ROWS < dl_now.nrows) panel_request(dl_now.plugin, dl_now.row[i - DL_ROWS].command);
    else if (i < dl_now.nbuttons) {
        if (dl_now.button[i].value[0]) panel_request(dl_now.plugin, dl_now.button[i].value);
        if (dl_now.once) dl_close();
    }
}

static uint8_t *dl_div(uint8_t *out) {
    CALL_OUT((div_new_fn)at(DIV_NEW), out, (void *)(base + B->div_location));
    uint8_t *inter = *(uint8_t **)(out + DL_DIV_INTER), *s = inter ? *(uint8_t **)(inter + DL_INTER_STYLE) : NULL;
    if (s) inter[DL_INTER_BLOCKS] = 1;
    return s;
}

static void dl_fill(uint8_t *s) {   // over all of its parent
    s[DL_S_POSITION] = 1;
    for (int k = 0; k < 4; k++) cr_put(s, DL_S_INSET + 8 * (size_t)k, 0, 0);
    for (int k = 0; k < 2; k++) cr_put(s, DL_S_SIZE + 8 * (size_t)k, 2, 1);
}

static int dl_push(uint8_t *div, const char *id, void *node, nh_click_fn click) {
    buf any;
    if (nh_element(any, id, node, click)) return -1;
    ((push_fn)at(CHILDREN_PUSH))(div + DL_DIV_CHILDREN, any);
    return 0;
}

// A round picture, a name with a second text after it, a text of several lines, and maybe a button
static void *dl_row(const struct dl_row *r, size_t i, void *style) {
    uint32_t strong = *(uint32_t *)((uint8_t *)style + STYLE_TITLE), faint = (strong & ~0xffu) | 0xb0;
    void *line = GAP(ROW(NEW()), ZOOMED(12)), *face = r->picture[0] ? view_picture(r->picture, 32, 0) : NULL;
    if (face) line = ADD_FIXED(line, DO(FLEX_NONE, DO(OVERFLOW_HIDDEN, F(ROUNDED, F(SIZE, face, ZOOMED(32)), ZOOMED(16)))));
    void *name = GAP(DO(ITEMS_CENTER, DO(FLEX_WRAP, ROW(NEW()))), ZOOMED(8));
    name = ADD_FIXED(name, dl_text(r->name, 40, 1, strong));
    if (r->second[0]) name = ADD_FIXED(name, dl_text(r->second, 60, 12, faint));
    void *words = ADD(GAP(COL(NEW()), ZOOMED(4)), name);
    if (r->text[0]) words = ADD(words, dl_text(r->text, DL_ROW_CHARS, 15, strong));
    if (r->command[0]) {
        char id[32];
        snprintf(id, sizeof id, "oncord-dialog-row-%zu", i);
        words = ADD(words, ADD_FIXED(ROW(NEW()), dl_button_sized(SMALL, DL_ROWS + (unsigned)i, kept(id), r->label, GREY, 0xffff, style)));
    }
    return ADD(line, F(MIN_W, DO(OVERFLOW_HIDDEN, DO(FLEX_1, words)), 0));
}

// The box of a dialog with rows. They scroll, between the title and the buttons, when they don't fit in
// the window.
static int dl_rows_box(uint8_t *box, const struct dl_data *d, void *style) {
    uint8_t *s = dl_div(box);
    if (!s) return -1;
    s[BX_DISPLAY] = 1, s[BX_DIRECTION] = 1, s[BX_ALIGN] = 6;   // stretch
    bx_fill(s, dl_surface(style));
    bx_len(s, BX_SIZE, DL_ROWS_WIDTH);
    cr_put(s, DL_S_MAX_SIZE, 2, 0.95f);
    cr_put(s, DL_S_MAX_SIZE + 8, 2, DL_ROWS_HEIGHT);
    bx_sides(s, BX_RADIUS, 12);
    bx_sides(s, BX_PADDING, 24);
    bx_len(s, BX_GAP + 8, 16);
    void *head = dl_head(d, style);
    cr_put(cr_node_style(&head), CR_S_SHRINK, 1, 0);
    if (dl_push(box, "oncord-dialog-head", head, dl_clicked)) return -1;

    static buf list;
    buf any;
    CALL_OUT((div_new_fn)at(DIV_NEW), list, (void *)(base + B->div_location));
    uint8_t *inter = *(uint8_t **)(list + DL_DIV_INTER);
    if (!inter || !(s = *(uint8_t **)(inter + DL_INTER_STYLE)) || inter[BX_ID_AT] != 0xff) return -1;
    inter[BX_ID_AT] = 2;   // ElementId::Name: gpui keeps a scroll position under it
    smol_static(inter + BX_ID_AT + 8, (struct rstr){d->place, strlen(d->place)});
    s[DL_S_OVERFLOW + 1] = 3;
    cr_put(s, CR_S_SHRINK, 1, 1);
    cr_put(s, DL_S_MIN_SIZE + 8, 0, 0);
    void *rows = GAP(COL(NEW()), ZOOMED(16));
    for (size_t i = 0; i < d->nrows; i++) rows = ADD(rows, dl_row(&d->row[i], i, style));
    if (dl_push(list, "oncord-dialog-rows", rows, dl_clicked)) return -1;
    CALL_OUT((into_any_fn)at(DIV_INTO_ANY), any, list);
    ((push_fn)at(CHILDREN_PUSH))(box + DL_DIV_CHILDREN, any);

    void *foot = dl_foot(d, style);
    cr_put(cr_node_style(&foot), CR_S_SHRINK, 1, 0);
    return d->nbuttons ? dl_push(box, "oncord-dialog-foot", foot, dl_clicked) : 0;
}

// One more at the end of the Vec, grown as Rust does it
static int dl_vec_push(struct ov_vec *v, const void *any) {
    if (v->len > v->cap || v->cap > 1 << 16 || (v->cap && !v->ptr)) return -1;   // not a Vec we know
    if (v->len == v->cap) {
        size_t cap = v->cap ? v->cap * 2 : 4;
        uint8_t *p = ((alloc_fn)at(RUST_ALLOC))(cap * 32, 8);
        if (!p) return -1;
        if (v->len) memcpy(p, v->ptr, v->len * 32);
        if (v->cap) ((void (*)(void *, size_t, size_t))NATIVE_AT(dl_b, DL_DEALLOC))(v->ptr, v->cap * 32, 8);
        v->ptr = p;
        v->cap = cap;
    }
    memcpy(v->ptr + v->len++ * 32, any, 32);
    return 0;
}

// Draws a filled box in the middle of the window, with everything behind it dimmed. The box's buttons, the X
// (DL_CLOSE) and a click beside it (DL_BESIDE) are told to `click`. 0 when it's in.
static int dl_show_box(struct ov_vec *v, uint8_t *box, void *style, nh_click_fn click) {
    buf scrim, any;
    uint8_t *s = dl_div(scrim);
    if (!s) return -1;
    dl_fill(s);
    s[CR_S_DISPLAY] = 1;
    s[CR_S_ALIGN_ITEMS] = 4;   // center
    s[DL_S_JUSTIFY] = 4;
    memset(s + DL_S_BACKGROUND, 0, 0x48);
    cr_put(s, DL_S_BACKGROUND + 16, 0, 0.7f);   // black, 70 %: {h, s, l, a} from +8

    // the whole scrim is a button you can't see, to close it with a click beside the box
    void *beside = dl_button(DL_BESIDE, "oncord-dialog-beside", " ", BARE, 0xffff, style);
    dl_fill(cr_node_style(&beside));
    cr_put(cr_node_style(&beside), DL_S_OPACITY, 1, 0);
    if (dl_push(scrim, "oncord-dialog-beside", beside, click)) return -1;

    CALL_OUT((into_any_fn)at(DIV_INTO_ANY), any, box);
    ((push_fn)at(CHILDREN_PUSH))(scrim + DL_DIV_CHILDREN, any);
    CALL_OUT((into_any_fn)at(DIV_INTO_ANY), any, scrim);
    return dl_vec_push(v, any);
}

// The same with a node in the box.
static int dl_show(struct ov_vec *v, void *node, void *style, nh_click_fn click) {
    buf box;
    if (!dl_div(box) || dl_push(box, "oncord-dialog", node, click)) return -1;
    return dl_show_box(v, box, style, click);
}

// A plugin's own window (dl_show) opens or closes. A dialog waits until it's gone, so that neither covers or
// closes the other.
static int dl_own;
static void dl_own_window(int open) {
    dl_own = open;
    if (open) cp_close_popovers(NULL);
    rd_redraw(DL_VIEW);
}

static int dl_which(void) {
    return dl_own ? 1 : !dl_open ? 0
        : dl_now.once            ? 3   // a question that takes a dialog's place
                                 : 2;
}

static void dl_draw(struct ov_vec *v, void *window, void **cx) {
    void *style = theme_style(cx[0]);
    buf box;
    int bad = dl_now.nrows ? dl_rows_box(box, &dl_now, style) || dl_show_box(v, box, style, dl_clicked)
                           : dl_show(v, dl_box(&dl_now, style), style, dl_clicked);
    if (bad) {
        dl_open = 0;
        return;
    }
    static const char *covered;   // from its first frame on, the scrim is over everything but a popover
    if (covered != dl_now.serial) cp_close_popovers(window);
    covered = dl_now.serial;
}

static void dl_list(struct ov_vec *v, void *window, void **cx) {
    static int started;
    if (!cx) return;
    rd_view(DL_VIEW, cx);
    rd_start();
    if (!started && dl_can_draw()) {   // tells the proxy that this Phoenix shows dialogs
        FILE *f = fopen(dl_active, "w");
        if (f) {
            fprintf(f, "%d\n", (int)getpid());
            fclose(f);
        }
        started = 1;
    }
    if (dl_open && !dl_own && dl_can_draw()) dl_draw(v, window, cx);
}

// Escape closes it; other keys don't reach what's behind.
static int dl_event(void *window, uint8_t *event, void *app) {
    (void)window;
    (void)app;
    if (!dl_open || dl_own || *(uint32_t *)event != CP_TAG_KEY_DOWN) return 0;
    const char *key = *(const char **)(event + CP_KEY_PTR);
    if (*(size_t *)(event + CP_KEY_LEN) == 6 && !memcmp(key, "escape", 6)) dl_close();
    return CP_SWALLOW;
}

// The plugin may show dialogs: oncord's dialogs.show(NAME, ...). 0 when it can.
static int dl_add(const struct native_build *b, const char *name) {
    if (!dl_state) {
        dl_state = -1;
        dl_b = b;
        path_of(dl_path, sizeof dl_path, "native-dialog.txt");
        path_of(dl_active, sizeof dl_active, "native-dialog-active");
        nf_enter();
        const struct dl_data *d = (const struct dl_data *)nf_get(&dl_file);
        dl_seen = d ? d->serial : NULL;   // from before this start
        nf_leave();
        cr_styles(b, DL_STYLE);
        rd_set_notify(NATIVE_AT(b, DL_NOTIFY));
#if NATIVE_LINUX
        rd_set_wait(b, DL_WAIT);
#endif
        if (nh_install(b, DL_TO_ANY, DL_CALL) || cp_install(b, dl_event) || ov_on_list(b, DL_OVERLAYS, dl_list)) return -1;
        rd_on_tick(dl_tick);
        cp_window = dl_which;
        dl_state = 1;
    }
    if (dl_state < 0 || dl_n == DL_MAX_PLUGINS) return -1;
    dl_plugins[dl_n++] = name;
    return 0;
}

#endif
