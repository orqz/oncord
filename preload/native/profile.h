// SPDX-License-Identifier: GPL-3.0-or-later
// Extra sections in a person's profile: docs/native-plugins.md, "Profile sections".

// PF_POPOUT  popout(out, &self, &person, window, cx): the small profile and the DM sidebar's, one
//            function. Its hook notes whose profile it is.
// PF_LAST    last(out, column, &args) -> column: the popout's last step, which adds the roles. Ours
//            go after it, as more children of that column.
// PF_FULL_VIEW  view(&model, cx, ...): the full profile. Its hook notes whose it is.
// PF_COLUMN  column(out, &parts, style): the full profile's left column. out holds its sections as a
//            Vec<node>; ours go in one node with the last of them, the note, above it.

// The plugin's Python half writes a file when Discord answers with the profile
// (core/profile_lines.py). Drawing reads that and asks for nothing.
#ifndef ONCORD_PROFILE_H
#define ONCORD_PROFILE_H

#include "panel.h"
#include "mouse.h"
#include "node_host.h"
#include "person_card.h"

enum {
    PF_POPOUT,
    PF_LAST,
    PF_FULL_VIEW,
    PF_COLUMN,
    PF_TO_ANY,
    PF_CALL,
    PF_NOTIFY,
    PF_STYLE,    // node -> &mut StyleRefinement
    PF_NFN,
    PF_WAIT = PF_NFN   // Linux only: Poller::wait, for redraw.h's tick
};
#define PF_NDATA 0

#include "profile.addr.h"

#define PF_MAX 8
#define PF_MAX_ITEMS 64
#define PF_VIEW 8           // redraw.h's slots: 8 the popout, 9 the DM sidebar's, 10 the full profile
#define PF_MSG 0xa000       // VIEW_MSG + PF_MSG + plugin * PF_MAX_ITEMS + item
#define PF_TOGGLE (PF_MAX_ITEMS - 1)   // that item is "show all" / "show less"

enum {
    PF_SMALL = 1,
    PF_FULL = 2
};

struct pf_plugin {
    const char *name;
    int where, order;
    char file_name[64], path[512];
    struct nf_file file;
};
static struct pf_plugin pf_plugins[PF_MAX];
static size_t pf_n;
static int pf_state;

// A file's lines: person<TAB>server or 0<TAB>look<TAB>shown at first or
// 0<TAB>heading<TAB>item<TAB>...
// An item: text, picture address, command, second line, colour, with 0x1f between them.
struct pf_line {
    uint64_t user, guild;
    char look;             // 'b' buttons with a picture, 'p' small labels, 'r' rows with two lines
    int first;
    const char *heading, *items;
};
struct pf_data {
    struct nf_data file;
    size_t n;
    struct pf_line line[];
};

static struct nf_data *pf_parse(FILE *f, const struct nf_data *was) {
    (void)was;
    size_t max = nf_lines(f);
    struct pf_data *d = calloc(1, sizeof *d + max * sizeof *d->line);
    if (!d) return NULL;
    char *line = NULL;
    size_t cap = 0;
    ssize_t got;
    while (d->n < max && (got = getline(&line, &cap, f)) > 0) {
        while (got && (line[got - 1] == '\n' || line[got - 1] == '\r')) line[--got] = 0;
        char *part[6], *p = line;
        int n = 0;
        while (n < 6 && p) {
            part[n++] = p;
            p = n < 6 ? strchr(p, '\t') : NULL;
            if (p) *p++ = 0;
        }
        if (n < 6 || !part[5][0]) continue;
        d->line[d->n++] = (struct pf_line){strtoull(part[0], NULL, 10), strtoull(part[1], NULL, 10), part[2][0],
            atoi(part[3]), keep(part[4]), keep(part[5])};
    }
    free(line);
    return &d->file;
}

// Its texts are keep()'s.
static int pf_find(size_t i, uint64_t user, uint64_t guild, struct pf_line *out) {
    int found = 0;
    nf_enter();
    const struct pf_data *d = (const struct pf_data *)nf_get(&pf_plugins[i].file);
    for (size_t k = 0; d && k < d->n && !found; k++)
        if (d->line[k].user == user && (!d->line[k].guild || d->line[k].guild == guild)) *out = d->line[k], found = 1;
    nf_leave();
    return found;
}

#define PF_HEADING_STYLE 13
#define PF_TEXT_STYLE 12
#define PF_NAME_STYLE 1

struct pf_item {
    char text[200], image[300], command[400], sub[200], colour[16];
};

static const char *pf_field(char *out, size_t n, const char *s) {
    size_t len = strcspn(s, "\x1f\t"), k = len < n ? len : n - 1;
    while (k && k < len && (s[k] & 0xc0) == 0x80) k--;
    memcpy(out, s, k);
    out[k] = 0;
    return s[len] == '\x1f' ? s + len + 1 : s + len;
}
// Returns where the next item begins, or NULL after the last.
static const char *pf_item(struct pf_item *it, const char *s) {
    s = pf_field(it->text, sizeof it->text, s);
    s = pf_field(it->image, sizeof it->image, s);
    s = pf_field(it->command, sizeof it->command, s);
    s = pf_field(it->sub, sizeof it->sub, s);
    s = pf_field(it->colour, sizeof it->colour, s);
    s += strcspn(s, "\t");
    return *s == '\t' ? s + 1 : NULL;
}

static int pf_can_draw(void) {
    static int can = -1;
    static const int need[] = {NODE_NEW, NODE_ADD, NODE_FLEX, NODE_COL, NODE_GAP, BG, PAD, ROUNDED, SIZE, JUSTIFY_CENTER, ITEMS_CENTER, FLEX_1,
        FLEX_NONE, FLEX_WRAP, MIN_W, OVERFLOW_HIDDEN, TEXT_STYLE, TEXT_COLOR, TEXT_SET, NODE_IMAGE, NODE_PUSH, REM,
        BUTTON_NEW, BUTTON_CLICK, BUTTON_RENDER, NODE_ID, THEME, RUST_ALLOC, CHILDREN_PUSH};
    if (can < 0) {
        can = cr_node_style != NULL;
        for (size_t i = 0; i < sizeof need / sizeof *need; i++) can &= fits(B, need[i]);
    }
    return can;
}

static void *pf_text(const char *s, size_t max, int text_style, uint32_t rgba) {
    char fit[240];
    buf t;
    panel_fit(fit, sizeof fit, s, max);
    text(t, kept(fit));
    void *n = ((text_style_fn)at(TEXT_STYLE))(NEW(), (uint16_t)text_style);
    return ((text_set_fn)at(TEXT_SET))(((text_color_fn)at(TEXT_COLOR))(n, rgba), t);
}

static int pf_shown_view;
static uint64_t pf_shown_user, pf_shown_guild;
static uint64_t pf_open_user;
static size_t pf_open_plugin;

static void *pf_button(size_t plugin, size_t item, const char *label, void *style) {
    char id[48];
    snprintf(id, sizeof id, "oncord-profile-%zu-%zu", plugin, item);
    const char *kid = kept(id);
    char fit[120];
    buf t, b, c;
    panel_fit(fit, sizeof fit, label, 24);
    text(t, kept(fit));
    CALL_OUT((button_new_fn)at(BUTTON_NEW), b, kid, strlen(kid), t);
    b[BUTTON_SIZE] = SMALL;
    b[BUTTON_VARIANT] = GREY;
    uint64_t msg[7] = {VIEW_MSG + PF_MSG + (uint64_t)(plugin * PF_MAX_ITEMS + item)};
    CALL_OUT((button_click_fn)at(BUTTON_CLICK), c, b, msg);
    return ((node_id_fn)at(NODE_ID))(((button_render_fn)at(BUTTON_RENDER))(c, style), kid, strlen(kid));
}

// A tile with the name's first letter, as Discord's servers without a picture.
static void *pf_initial(const char *name, uint32_t rgba) {
    char first[8];
    size_t n = 1;
    while (n < sizeof first - 1 && (name[n] & 0xc0) == 0x80) n++;
    snprintf(first, sizeof first, "%.*s", (int)n, name);
    void *tile = DO(JUSTIFY_CENTER, DO(ITEMS_CENTER, ROW(NEW())));
    tile = F(ROUNDED, U(BG, F(SIZE, tile, ZOOMED(32)), (rgba & ~0xffu) | 0x14), ZOOMED(8));
    return ADD(tile, pf_text(first, 1, PF_NAME_STYLE, rgba));
}

// Rows with a command are clicked with the mouse itself (mouse.h), which works in every view.

static int pf_over = -1, pf_pressed = -1;
static uint32_t pf_tint;

// The window whose full profile a click opened a channel from. Drawn once more, it's still there
// and is closed (cp_close_popovers).
static void *pf_done_with;

static void pf_command(size_t i, size_t item, void *window, void *app) {
    struct pf_line l;
    struct pf_item it;
    if (i >= pf_n || !native_on(pf_plugins[i].name) || !pf_find(i, pf_shown_user, pf_shown_guild, &l)) return;
    LOG("profile: %s item %zu\n", pf_plugins[i].name, item);
    const char *s = l.items;
    for (size_t k = 0; s && k <= item; k++) s = pf_item(&it, s);
    if (!it.command[0]) return;
    struct pc_click go = {.window = window};
    if (!strncmp(it.command, "channel ", 8)) go.channel = strtoull(it.command + 8, NULL, 10);
    if (!go.channel) panel_request(pf_plugins[i].name, it.command);
    else if (window && pc_opens_channels() && pc_run(&go, app)) {
        pf_done_with = window;
        rd_redraw(pf_shown_view);
    }
}

static void pf_row_heard(int which, const struct ms_event *e) {
    int over = e->over ? which : pf_over == which ? -1
                                                  : pf_over;
    if (over != pf_over) pf_over = over, rd_redraw(pf_shown_view);
    if (e->kind == MS_DOWN) pf_pressed = which;
    if (e->kind != MS_UP || pf_pressed != which) return;
    pf_pressed = -1;
    if (e->over) pf_command((size_t)which / PF_MAX_ITEMS, (size_t)which % PF_MAX_ITEMS, e->window, e->app);
}

static void pf_row_box(bx_box box, int which) {
    uint8_t *s = bx_new(box);
    if (!s) return;
    cr_put(s, BX_SIZE, 2, 1);
    cr_put(s, BX_SIZE + 8, 2, 1);
    for (int c = 0; c < 4; c++) bx_side(s, BX_RADIUS, c, 8);
    if (pf_over == which) bx_fill(s, pf_tint);
    s[MS_CURSOR] = MS_HAND;
    ms_listen(box, pf_row_heard, which);
}

static void *pf_clickable(void *row, size_t i, size_t item) {
    void *over = ms_is_over && bx_text_new ? NEW() : NULL;
    uint8_t *s = over ? cr_node_style(&over) : NULL;
    if (!s) return row;
    s[CR_S_POSITION] = 1;
    for (int k = 0; k < 4; k++) cr_put(s, CR_S_INSET + 8 * (size_t)k, 0, ZOOMED(-4));
    ms_node(over, pf_row_box, (int)(i * PF_MAX_ITEMS + item));
    return ADD_FIXED(row, over);
}

// buttons 0: the view doesn't know our messages, so every item shows and none is a button. Rows can
// still be clicked.
static void *pf_section(size_t i, const struct pf_line *l, int buttons, void *style) {
    uint32_t strong = *(uint32_t *)((uint8_t *)style + STYLE_TITLE), faint = (strong & ~0xffu) | 0xb0;
    size_t total = 1;
    for (const char *s = l->items; (s = strchr(s, '\t')); s++) total++;
    if (total > PF_TOGGLE) total = PF_TOGGLE;
    pf_tint = (strong & ~0xffu) | 0x14;
    int open = pf_open_user == l->user && pf_open_plugin == i;
    size_t show = buttons && l->first && total > (size_t)l->first && !open ? (size_t)l->first : total;

    void *list = l->look == 'r' ? GAP(COL(NEW()), ZOOMED(8)) : GAP(DO(ITEMS_CENTER, DO(FLEX_WRAP, ROW(NEW()))), ZOOMED(l->look == 'p' ? 4 : 8));
    const char *at_ = l->items;
    for (size_t k = 0; k < show && at_; k++) {
        struct pf_item it;
        at_ = pf_item(&it, at_);
        void *n;
        void *picture = it.image[0] ? view_picture(kept(it.image), l->look == 'r' ? 32 : 14, 0) : NULL;
        if (l->look == 'p') {
            n = DO(ITEMS_CENTER, GAP(ROW(F(ROUNDED, U(BG, NEW(), (strong & ~0xffu) | 0x14), ZOOMED(4))), ZOOMED(4)));
            uint32_t rgba = cr_rgb(it.colour);
            if (rgba) n = ADD_FIXED(n, DO(FLEX_NONE, F(SIZE, F(ROUNDED, U(BG, NEW(), rgba), ZOOMED(5)), ZOOMED(10))));
            n = F(PAD, ADD(n, pf_text(it.text, 40, PF_TEXT_STYLE, strong)), ZOOMED(4));
        } else {
            n = DO(ITEMS_CENTER, GAP(ROW(NEW()), ZOOMED(l->look == 'r' ? 12 : 4)));
            if (picture && l->look == 'b')   // the platforms' pictures are for a white tile
                picture = F(PAD, F(ROUNDED, U(BG, ADD_FIXED(NEW(), picture), 0xffffffff), ZOOMED(4)), ZOOMED(3));
            else if (picture) picture = F(ROUNDED, picture, ZOOMED(8));
            else if (l->look == 'r') picture = pf_initial(it.text, strong);
            if (picture) n = ADD_FIXED(n, DO(FLEX_NONE, DO(OVERFLOW_HIDDEN, picture)));
            if (l->look == 'r') {
                void *words = COL(NEW());
                words = ADD(words, DO(OVERFLOW_HIDDEN, pf_text(it.text, 60, PF_NAME_STYLE, strong)));
                if (it.sub[0]) words = ADD(words, pf_text(it.sub, 60, PF_TEXT_STYLE, faint));
                n = ADD(n, DO(OVERFLOW_HIDDEN, DO(FLEX_1, words)));
                if (it.command[0] && (strncmp(it.command, "channel ", 8) || pc_opens_channels())) n = pf_clickable(n, i, k);
            } else if (it.command[0] && buttons) {
                n = ADD_FIXED(n, pf_button(i, k, it.text, style));
            } else {
                n = ADD(n, pf_text(it.text, 24, PF_TEXT_STYLE, strong));
            }
        }
        list = l->look == 'r' ? ADD(list, n) : ADD_FIXED(list, DO(FLEX_NONE, n));
    }
    if (buttons && (show < total || open)) {
        char more[32];
        snprintf(more, sizeof more, open ? "Show less" : "+%zu more", total - show);
        list = ADD_FIXED(list, DO(FLEX_NONE, pf_button(i, PF_TOGGLE, more, style)));
    }
    void *s = GAP(COL(NEW()), ZOOMED(8));
    if (l->heading[0]) s = ADD(s, pf_text(l->heading, 60, PF_HEADING_STYLE, faint));
    return ADD(s, list);
}

static void *pf_sections(int where, uint64_t user, uint64_t guild, int buttons, void *style) {
    void *all = NULL;
    for (size_t i = 0; i < pf_n; i++) {
        struct pf_line l;
        if (!(pf_plugins[i].where & where) || !native_on(pf_plugins[i].name) || !pf_find(i, user, guild, &l)) continue;
        void *s = pf_section(i, &l, buttons, style);
        all = ADD(all ? all : GAP(COL(NEW()), ZOOMED(where == PF_FULL ? 24 : 12)), s);
    }
    return all;
}

static void pf_show(int slot, uint64_t user, uint64_t guild, void **cx) {
    pf_shown_view = slot, pf_shown_user = user, pf_shown_guild = guild;
    rd_view(slot, cx);
    rd_start();
}

static void pf_clicked(uint32_t button) {
    uint32_t idx = button - PF_MSG;
    if (idx >= PF_MAX * PF_MAX_ITEMS || idx / PF_MAX_ITEMS >= pf_n) return;
    size_t i = idx / PF_MAX_ITEMS, item = idx % PF_MAX_ITEMS;
    struct pf_line l;
    if (!native_on(pf_plugins[i].name) || !pf_find(i, pf_shown_user, pf_shown_guild, &l)) return;
    if (item == PF_TOGGLE) {
        int open = pf_open_user == l.user && pf_open_plugin == i;
        pf_open_user = open ? 0 : l.user;
        pf_open_plugin = i;
        rd_redraw(pf_shown_view);
        return;
    }
    pf_command(i, item, NULL, NULL);
}

#define PF_ANY 0x20   // sizeof(AnyElement); its first word is 0 in a None
typedef void *(*pf_popout_fn)(void *out, uint8_t *self, void *person, void *window, void **cx);
typedef void *(*pf_last_fn)(void *out, void *column, void *args);
static pf_popout_fn pf_orig_popout;
static pf_last_fn pf_orig_last;

static struct {
    void **cx;
    uint8_t *self;
} pf_now;

static uint64_t pf_guild(const uint8_t *self) {
    return *(const uint64_t *)(self + PF_SELF_GUILD) == 1 ? *(const uint64_t *)(self + PF_SELF_GUILD + 8) : 0;
}

static int pf_element(void *out, int slot, uint8_t *self, void **cx) {
    uint64_t user = *(uint64_t *)(self + PF_SELF_USER), guild = pf_guild(self);
    if (!pf_can_draw() || !user || !cx) return 0;
    pf_show(slot, user, guild, cx);
    if (user != pf_open_user) pf_open_user = 0;
    void *style = theme_style(cx[0]);
    void *node = pf_sections(PF_SMALL, user, guild, 1, style);
    if (!node) return 0;
    return !nh_element(out, "oncord-profile", node, pf_clicked);
}

static void *pf_popout(void *out, uint8_t *self, void *person, void *window, void **cx) {
    pf_now.cx = cx, pf_now.self = self;
    void *r = CALL_OUT(pf_orig_popout, out, self, person, window, cx);
    pf_now.cx = NULL, pf_now.self = NULL;
    return r;
}

static void *pf_last(void *out, void *column, void *args) {
    void *r = CALL_OUT(pf_orig_last, out, column, args);
    buf any;
    uint8_t *self = pf_now.self;
    if (self && pf_element(any, PF_VIEW + (self[PF_SELF_KIND] != 0), self, pf_now.cx))
        ((push_fn)at(CHILDREN_PUSH))((uint8_t *)out + 0x40, any);
    return r;
}

typedef void *(*pf_view_fn)(uint8_t *model, void **cx, void *b, void *c);
typedef void *(*pf_column_fn)(void *out, void *parts, void *style);
static pf_view_fn pf_orig_view;
static pf_column_fn pf_orig_column;
static uint64_t pf_full_user;

static void *pf_view(uint8_t *model, void **cx, void *b, void *c) {
    pf_full_user = *(uint64_t *)(model + PF_MODEL_USER);
    pf_show(PF_VIEW + 2, pf_full_user, 0, cx);
    if (pf_done_with) {
        cp_close_popovers(pf_done_with);
        cp_only_next = 1;
        pf_done_with = NULL;
    }
    void *r = pf_orig_view(model, cx, b, c);
    pf_full_user = 0;
    return r;
}

static void *pf_column(void *out, void *parts, void *style) {
    void *r = CALL_OUT(pf_orig_column, out, parts, style);
    struct {
        size_t cap;
        void **ptr;
        size_t len;
    } *v = (void *)((uint8_t *)out + PF_COLUMN_SECTIONS);
    if (!pf_full_user || !v->len || !pf_can_draw()) return r;
    void *ours = pf_sections(PF_FULL, pf_full_user, 0, 0, style);
    if (ours) v->ptr[v->len - 1] = ADD(ADD(GAP(COL(NEW()), ZOOMED(24)), ours), v->ptr[v->len - 1]);
    return r;
}

// Draws the last profile again if a file of ours changed.
static void pf_tick(void) {
    static const struct nf_data *seen[PF_MAX];
    int changed = 0;
    nf_enter();
    for (size_t i = 0; i < pf_n; i++) {
        const struct nf_data *d = nf_get(&pf_plugins[i].file);
        changed |= d != seen[i];
        seen[i] = d;
    }
    nf_leave();
    if (changed && pf_shown_user) rd_redraw(pf_shown_view);
}

#if NATIVE_MAC
// Rust returns these three functions' big values through x8, and ours take `out` first.
#define PF_X8(name) \
    __asm__(".text\n.p2align 2\n.private_extern _oncord_" #name "_stub\n_oncord_" #name "_stub:\n" \
            "    mov x4, x3\n    mov x3, x2\n    mov x2, x1\n    mov x1, x0\n    mov x0, x8\n" \
            "    b _oncord_" #name "\n"); \
    void oncord_##name##_stub(void)
#define PF_SEEN __attribute__((used, visibility("hidden"))) void *
PF_SEEN oncord_pf_popout(void *out, uint8_t *self, void *person, void *window, void **cx) { return pf_popout(out, self, person, window, cx); }
PF_SEEN oncord_pf_last(void *out, void *column, void *args) { return pf_last(out, column, args); }
PF_SEEN oncord_pf_column(void *out, void *parts, void *style) { return pf_column(out, parts, style); }
PF_X8(pf_popout);
PF_X8(pf_last);
PF_X8(pf_column);
#define PF_DETOUR(name) ((void *)oncord_##name##_stub)
#else
#define PF_DETOUR(name) ((void *)name)
#endif

static int pf_install(const struct native_build *b) {
    cr_styles(b, PF_STYLE);
    rd_set_notify(NATIVE_AT(b, PF_NOTIFY));
#if NATIVE_LINUX
    rd_set_wait(b, PF_WAIT);
#endif
    if (nh_install(b, PF_TO_ANY, PF_CALL)) return -1;
    pf_orig_popout = (pf_popout_fn)native_hook(b, PF_POPOUT, PF_DETOUR(pf_popout));
    if (pf_orig_popout) pf_orig_last = (pf_last_fn)native_hook(b, PF_LAST, PF_DETOUR(pf_last));
    pf_orig_view = (pf_view_fn)native_hook(b, PF_FULL_VIEW, (void *)pf_view);
    if (pf_orig_view) pf_orig_column = (pf_column_fn)native_hook(b, PF_COLUMN, PF_DETOUR(pf_column));
    rd_on_tick(pf_tick);
    LOG("profile: small %s, full %s\n", pf_orig_last ? "hooked" : "not hooked", pf_orig_column ? "hooked" : "not hooked");
    return pf_orig_last || pf_orig_column ? 0 : -1;
}

// Shows native-profile-<file>.txt while the plugin is on. where: PF_SMALL, PF_FULL or both. 0 when
// in.
static int pf_add(const struct native_build *b, const char *name, const char *file, int where, int order) {
    if (!pf_state) pf_state = pf_install(b) ? -1 : 1;
    if (pf_state < 0 || pf_n == PF_MAX) return -1;
    size_t at_ = pf_n++;
    for (; at_ && pf_plugins[at_ - 1].order > order; at_--) pf_plugins[at_] = pf_plugins[at_ - 1];
    struct pf_plugin *p = &pf_plugins[at_];
    *p = (struct pf_plugin){.name = name, .where = where, .order = order, .file = {.parse = pf_parse}};
    snprintf(p->file_name, sizeof p->file_name, "%s", file);
    for (size_t i = 0; i < pf_n; i++) {
        cr_path(pf_plugins[i].path, sizeof pf_plugins[i].path, pf_plugins[i].file_name);
        pf_plugins[i].file.path = pf_plugins[i].path;
    }
    return 0;
}

#endif
