// SPDX-License-Identifier: GPL-3.0-or-later
// The page's parts, built from Phoenix's own

static void *view_text(node_text_fn f, const char *s, void *style) {
    buf t;
    text(t, s);
    return f(t, style);
}

static void *view_switch(struct plugin *p, size_t index, void *style) {
    buf label, desc;
    text(label, p->label);
    text(desc, p->desc);
    building = (long)index;
    void *row = ((switch_row_fn)at(SWITCH_ROW))(p->id, strlen(p->id), label, desc, p->on, 0, style);
    building = -1;
    return ((wrap_node_fn)at(SETTING_WRAP))(p->id, strlen(p->id), row);
}

// Does this Phoenix have the parts for headings and dividers? 1 yes, checked once.
static int looks = -1;
static int have_looks(void) {
    if (looks < 0) {
        looks = 1;
        for (int i = TEXT_STYLE; i < APP_NOTIFY; i++) looks &= fits(B, i);
    }
    return looks;
}

// Lets a node shrink below its text's one-line width (min-width 0). Without the looks there is no
// MIN_W.
static void *may_shrink(void *node) {
    return have_looks() ? ((node_f_fn)at(MIN_W))(node, 0) : node;
}

// Puts rows in a card: GROUP takes a Vec<node> (cap, ptr, len), Rust-allocated.
static void *view_group(void **rows, size_t n) {
    struct {
        size_t cap;
        void **ptr;
        size_t len;
    } v = {n, ((alloc_fn)at(RUST_ALLOC))(n * sizeof *rows, 8), n};
    if (!v.ptr) return NULL;
    for (size_t i = 0; i < n; i++) v.ptr[i] = may_shrink(rows[i]);
    return ((group_fn)at(GROUP))(&v);
}

// A section heading: Discord's text style 7, semibold, in the title's colour
enum {
    HEADING_STYLE = 7
};
static void *view_heading_as(const char *s, int text_style, void *style) {
    if (!have_looks()) return view_text((node_text_fn)at(TITLE_TEXT), s, style);
    buf t;
    text(t, s);
    void *n = ((text_style_fn)at(TEXT_STYLE))(((node0_fn)at(NODE_NEW))(), (uint16_t)text_style);
    n = ((text_color_fn)at(TEXT_COLOR))(n, *(uint32_t *)((uint8_t *)style + STYLE_TITLE));
    return ((text_set_fn)at(TEXT_SET))(n, t);
}
static void *view_heading(const char *s, void *style) { return view_heading_as(s, HEADING_STYLE, style); }

// The line between sections, or NULL.
static void *view_divider(void *style) {
    return have_looks() ? ((divider_fn)at(DIVIDER))(style) : NULL;
}

// Cards, sections and buttons, laid out like Vencord's page

#define NEW() (((node0_fn)at(NODE_NEW))())
// Every child may shrink, so text wraps and a row's control stays at the right edge
#define ADD(a, b) (((node2_fn)at(NODE_ADD))((a), may_shrink(b)))
#define COL(n) (((node1_fn)at(NODE_COL))(((node1_fn)at(NODE_FLEX))(n)))
#define ROW(n) (((node1_fn)at(NODE_FLEX))(n))
#define GAP(n, px) (((gap_fn)at(NODE_GAP))((n), (px)))
#define F(fn, n, px) (((node_f_fn)at(fn))((n), (px)))
#define U(fn, n, v) (((node_u_fn)at(fn))((n), (v)))
#define DO(fn, n) (((node1_fn)at(fn))(n))
#define ADD_FIXED(a, b) (((node2_fn)at(NODE_ADD))((a), (b)))   // keeps b's min width
#define ZOOMED(px) ((px) * ((rem_fn)at(REM))(1))               // our px don't follow Discord's zoom by themselves
#define DESC(s) view_text((node_text_fn)at(DESC_TEXT), (s), style)

enum {
    CARD = 0xffffff06,
    ACCENT_BG = 0x4043ee2e,
    ACCENT_EDGE = 0x4043ee66,
    WHITE = 0xffffffff,
    CORD_BLUE = 0xa9abffff,    // "cord" on the banner
    WARN_BG = 0xf0b23214,
    WARN_EDGE = 0xf0b23259
};

// A card: rounded, thin border, padded, children top to bottom.
static void *view_card(uint32_t bg, uint32_t edge, void *style) {
    if (!edge) edge = *(uint32_t *)((uint8_t *)style + STYLE_DIVIDER);
    void *c = GAP(COL(NEW()), ((rem_fn)at(REM))(2));
    c = F(PAD, F(ROUNDED, U(BORDER_COLOR, DO(BORDER_1, U(BG, c, bg)), edge), 8), 16);
    return c;
}

enum {
    SUBHEADING_STYLE = 3
};   // Vencord's "Quick Actions", "Settings": a switch label's size, semibold

// A section: a heading (with an optional hint under it), then its content.
static void *view_section(const char *title, const char *hint, void *content, void *style) {
    void *s = GAP(COL(NEW()), ZOOMED(12)), *top = GAP(COL(NEW()), 2);
    top = ADD(top, view_heading_as(title, SUBHEADING_STYLE, style));
    if (hint) top = ADD(top, DESC(hint));
    s = ADD(s, top);
    return content ? ADD(s, content) : s;
}

// One of Discord's buttons. icon by name or NULL; with no label (""), a square with the icon.
enum {
    BLUE = 0,
    GREY = 1,
    RED = 3,
    BRIGHT = 5,   // white in every theme
    BARE = 8
};   // BUTTON_VARIANT
enum {
    SMALL,
    MEDIUM,
    LARGE
};   // BUTTON_SIZE
static void *view_button_sized(int size, const char *id, const char *label, int variant, const char *icon, int action, void *style) {
    buf t, b, c;
    text(t, label);
    CALL_OUT((button_new_fn)at(BUTTON_NEW), b, id, strlen(id), t);
    b[BUTTON_SIZE] = (uint8_t)size;
    b[BUTTON_VARIANT] = (uint8_t)variant;
    uint16_t shown = icon ? icon_named(icon, 0xffff) : 0xffff;
    *(uint16_t *)(b + BUTTON_ICON) = label[0] ? shown : 0xffff;
    if (!label[0]) *(uint16_t *)(b + BUTTON_ONLY_ICON) = shown;
    uint64_t msg[7] = {VIEW_MSG + BUTTON_MSG + (uint64_t)action};   // a SystemMsg's 0x38 bytes
    CALL_OUT((button_click_fn)at(BUTTON_CLICK), c, b, msg);
    void *n = ((button_render_fn)at(BUTTON_RENDER))(c, style);
    return ((node_id_fn)at(NODE_ID))(n, id, strlen(id));
}
static void *view_button(const char *id, const char *label, int variant, const char *icon, int action, void *style) {
    return view_button_sized(LARGE, id, label, variant, icon, action, style);
}

// Rows of `per` equal columns, `gap` px apart, or one below the other when narrower than CELL_MIN; cells of a row
// are equally high. Each sits in a box without padding, so all columns are equally wide.
#define CELL_MIN 180
static void *view_grid(void **cells, size_t n, size_t per, float gap) {
    void *g = GAP(COL(NEW()), gap);
    for (size_t i = 0; i < n; i += per) {
        void *r = DO(FLEX_WRAP, GAP(ROW(NEW()), gap));
        for (size_t k = 0; k < per; k++) {
            void *box = F(MIN_W, DO(FLEX_1, ROW(NEW())), ZOOMED(CELL_MIN));
            if (i + k < n) box = ADD(box, DO(OVERFLOW_HIDDEN, F(MIN_W, DO(FLEX_1, cells[i + k]), 0)));
            r = ADD_FIXED(r, box);
        }
        g = ADD(g, r);
    }
    return g;
}

// Something to do: a name, a sentence and a button at the right (or below, without room).
static void *view_action(const char *name, const char *desc, void *button, void *style) {
    void *words = GAP(COL(NEW()), 2);
    words = ADD(ADD(words, view_heading_as(name, SUBHEADING_STYLE, style)), DESC(desc));
    void *r = GAP(DO(FLEX_WRAP, DO(ITEMS_CENTER, ROW(NEW()))), 12);
    return ADD_FIXED(ADD_FIXED(r, F(MIN_W, DO(FLEX_1, words), ZOOMED(180))), DO(FLEX_NONE, button));
}

// Equally wide buttons, as many to a line as fit.
static void *view_tiles(void **b, size_t n) {
    void *r = GAP(DO(FLEX_WRAP, ROW(NEW())), 8);
    for (size_t i = 0; i < n; i++) r = ADD_FIXED(r, F(MIN_W, DO(FLEX_1, b[i]), ZOOMED(180)));
    return r;
}

// Adds a section with a line above it (our own line: Discord's brings a 40 px margin).
static void *view_next(void *page, void *section, void *style) {
    if (!section) return page;
    // the gap between two empty nodes: half a px of padding on both sides rounds to nothing at 100 %
    void *line = ADD(ADD(GAP(COL(NEW()), 1), NEW()), NEW());
    return ADD(ADD(page, U(BG, line, *(uint32_t *)((uint8_t *)style + STYLE_DIVIDER))), section);
}

// oncord's own pictures, by their place in ONCORD_PICTURES (core/host.py); the proxy answers these
// addresses. Phoenix keeps a picture by its address: when one changes, raise the number after a_.
#define OWN_PICTURE(n) "https://cdn.discordapp.com/avatars/1000000000000000001/a_300000000000000000000000000000" n ".webp"
#define LOGO_PICTURE OWN_PICTURE("00")
#define BUNNY_PICTURES OWN_PICTURE("05"), OWN_PICTURE("06")
#define BUNNY_FACES \
    OWN_PICTURE("07"), OWN_PICTURE("08"), OWN_PICTURE("09"), OWN_PICTURE("10"), OWN_PICTURE("11"), \
        OWN_PICTURE("12"), OWN_PICTURE("13"), OWN_PICTURE("14"), OWN_PICTURE("15"), OWN_PICTURE("16")
static void *view_picture(const char *address, float side, int moves) {
    if (!fits(B, NODE_IMAGE) || !fits(B, NODE_PUSH)) return NULL;
    static uint8_t leaf[0xc0] __attribute__((aligned(16)));
    uint8_t url[24] __attribute__((aligned(8)));
    memset(leaf, 0, sizeof leaf);
    smol_static(url, (struct rstr){address, strlen(address)});
#ifdef __APPLE__   // the leaf goes where x8 says, see who_reacted
    typedef struct {
        uint8_t b[0xa8];
    } leaf_t;
    *(leaf_t *)leaf = ((leaf_t (*)(void *, float, uint32_t))at(NODE_IMAGE))(url, side, 0);
#else
    ((void *(*)(void *, void *, float, uint32_t))at(NODE_IMAGE))(leaf, url, side, 0);
#endif
    leaf[IMAGE_MOVES] = (uint8_t)moves;
    return DO(FLEX_NONE, ((void *(*)(void *, void *))at(NODE_PUSH))(NEW(), leaf));
}

// Text in one of Discord's styles and a colour of its own.
static void *view_styled(const char *s, int text_style, uint32_t rgba) {
    buf t;
    text(t, s);
    void *n = ((text_style_fn)at(TEXT_STYLE))(NEW(), (uint16_t)text_style);
    return ((text_set_fn)at(TEXT_SET))(((text_color_fn)at(TEXT_COLOR))(n, rgba), t);
}

// Text in a colour of its own, whatever the theme. part: TITLE_TEXT or DESC_TEXT.
static void *view_coloured(int part, const char *s, uint32_t rgba, void *style) {
    return ((text_color_fn)at(TEXT_COLOR))(view_text((node_text_fn)at(part), s, style), rgba);
}

// The logo in white on a tile of its blue (the svg hook serves LOGO_SVG for LOGO_PATH).
static void *view_logo(void) {
    if (!svg_hooked) return NULL;   // the path would load nothing
    buf svg;
#ifdef __APPLE__   // CALL_OUT passes no floats there and the size is one, so x8 the way C does it
    typedef struct {
        uint8_t b[0x38];
    } made;
    *(made *)svg = ((made (*)(const char *, size_t, float))at(SVG_NEW_STR))(LOGO_PATH, sizeof LOGO_PATH - 1, 48);
#else
    CALL_OUT((svg_new_fn)at(SVG_NEW_STR), svg, LOGO_PATH, sizeof LOGO_PATH - 1, 48);
#endif
    *(uint32_t *)(svg + 8) = 1;             // has a colour:
    *(uint32_t *)(svg + 0xc) = 0xffffffff;  // white
    void *tile = DO(JUSTIFY_CENTER, DO(ITEMS_CENTER, ROW(NEW())));
    tile = DO(FLEX_NONE, F(ROUNDED, U(BG, F(SIZE, tile, 64), 0x4043eeff), 16));
    return ((svg_child_fn)at(SVG_CHILD))(tile, svg);
}
