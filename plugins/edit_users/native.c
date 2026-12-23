// SPDX-License-Identifier: GPL-3.0-or-later
// EditUsers: a window with text fields for one person's name, picture and name colour, and that colour in
// chat (chat_rows.h). plugin.py writes native-edit-users.txt:
//     message id<TAB>RRGGBB
//     @open<TAB>a number that changes with each opening, @id, @who, @face (an address), @name, @picture, @colour
// Save writes "!EditUsers<TAB>save <id>" and the three texts, each after a 0x1f, to native-requests.txt.

// It's drawn like dialog.h's dialogs, but each text field is an element of its own: a field's message only
// says what its text is now, so its handler has to say which field that is.

#include "../../preload/native/dialog.h"
#include "native.addr.h"

#define EU "EditUsers"
#define EU_WIDTH 440.0f
#define EU_PAD 24.0f
#define EU_GAP 16.0f
#define EU_SAVE 0
#define EU_RESET 1
#define EU_MAX_TEXT 1000
#define EU_SEP 0x1f
#define EU_FIELD_H 44.0f
#define EU_STEP_MS 25
#define EU_STEPS 12             // looks at most at one field, before the next one comes anyway
#define EU_S_RADII 0x130        // StyleRefinement: 4 x Option<AbsoluteLength>, tag 0 px
#if NATIVE_LINUX
#define EU_WINDOW_FOCUS 0x4368  // Window: the focused element's id, two u32, the first 0 for none
#else
#define EU_WINDOW_FOCUS 0x4348
#endif

enum {
    EU_F_NAME,
    EU_F_PICTURE,
    EU_F_COLOUR,
    EU_NFIELDS
};
static const struct {
    const char *element, *input, *label, *empty;
} EU_FIELDS[EU_NFIELDS] = {
    {"oncord-edit-name", "oncord-edit-name-text", "Name", "Their own name"},
    {"oncord-edit-picture", "oncord-edit-picture-text", "Picture", "A web address or a file on this computer"},
    {"oncord-edit-colour", "oncord-edit-colour-text", "Name colour in chat", "Such as #ff8800"},
};

static struct cr_table *eu_table;
static const struct native_build *eu_b;
static int eu_open;
static const char *eu_seen;                  // the last opening that was shown or was there at the start
static const char *eu_id, *eu_who, *eu_face;
static const char *eu_text[EU_NFIELDS];      // keep()'s
static uint64_t eu_before;                   // what had the keyboard when it opened
static void *eu_window, *eu_app;

// A field takes the keyboard when it is first drawn. So they come one after the other, the last one
// first: the name has the keyboard in the end, and Tab knows the focus id of each.
static int eu_shown;                         // how many fields are there, from the bottom
static int eu_looks;
static uint64_t eu_focus_id[EU_NFIELDS];

static uint64_t eu_focused(const void *window) {
    uint64_t id;
    memcpy(&id, (const uint8_t *)window + EU_WINDOW_FOCUS, sizeof id);
    return (uint32_t)id ? id : 0;
}

static void eu_give_focus(uint64_t id) {
    ((void (*)(void *, const uint64_t *, void *))NATIVE_AT(eu_b, EU_FOCUS))(eu_window, &id, eu_app);
}

static void eu_close(void) {
    if (eu_open && eu_window && eu_before) eu_give_focus(eu_before);
    eu_open = 0;
    dl_own_window(0);
}

static void eu_next_field(void) {
    if (!eu_open || !eu_window) return;
    uint64_t now = eu_focused(eu_window);
    int f = EU_NFIELDS - eu_shown;
    uint64_t was = f + 1 < EU_NFIELDS ? eu_focus_id[f + 1] : eu_before;
    if (now && now != was) eu_focus_id[f] = now;
    else if (++eu_looks < EU_STEPS) {
        rd_after(EU_STEP_MS, eu_next_field);
        return;
    }
    eu_looks = 0;
    if (eu_shown == EU_NFIELDS) return;
    eu_shown++;
    rd_redraw(DL_VIEW);
    if (rd_after(EU_STEP_MS, eu_next_field)) eu_shown = EU_NFIELDS;
}

// Tab: the field after the one with the keyboard, or before it
static void eu_tab(int back) {
    uint64_t now = eu_focused(eu_window);
    for (int f = 0; f < EU_NFIELDS; f++) {
        uint64_t to = eu_focus_id[(f + (back ? EU_NFIELDS - 1 : 1)) % EU_NFIELDS];
        if (now && now == eu_focus_id[f] && to) {
            eu_give_focus(to);
            return;
        }
    }
    if (eu_focus_id[0]) eu_give_focus(eu_focus_id[0]);
}

static const char *eu_opt(const char *key) {
    const char *v = cr_opt(eu_table, key);
    return v ? v : "";
}

static void eu_tick(void) {
    cr_reload(eu_table);
    const char *serial = eu_opt("open");
    if (strcmp(serial, eu_seen)) {
        eu_seen = keep(serial);
        if (*serial && native_on(EU)) {
            eu_id = keep(eu_opt("id")), eu_who = keep(eu_opt("who")), eu_face = keep(eu_opt("face"));
            eu_text[EU_F_NAME] = keep(eu_opt("name"));
            eu_text[EU_F_PICTURE] = keep(eu_opt("picture"));
            eu_text[EU_F_COLOUR] = keep(eu_opt("colour"));
            eu_open = 1;
            eu_window = NULL;                // the first draw notes the keyboard
            dl_own_window(1);
        }
    }
    if (eu_open && !native_on(EU)) eu_close();
}

// "#f80", "ff8800" -> 0xRRGGBBff, or 0
static uint32_t eu_rgba(const char *s) {
    if (*s == '#') s++;
    uint32_t v = 0;
    size_t n = 0;
    for (; s[n]; n++) {
        char c = (char)(s[n] | 0x20);
        int digit = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10
                                                                          : -1;
        if (digit < 0 || n == 6) return 0;
        v = v << 4 | (uint32_t)digit;
    }
    if (n != 3 && n != 6) return 0;
    if (n == 3) v = (v >> 8 & 15) * 0x110000 | (v >> 4 & 15) * 0x1100 | (v & 15) * 0x11;
    return v << 8 | 0xff;
}

static void eu_send(int reset) {
    char line[4 * EU_MAX_TEXT];
    int n = snprintf(line, sizeof line, "%s %s", reset ? "reset" : "save", eu_id);
    for (int f = 0; !reset && f < EU_NFIELDS && n < (int)sizeof line; f++)
        n += snprintf(line + n, sizeof line - (size_t)n, "%c%s", EU_SEP, eu_text[f]);
    panel_request(EU, line);
    eu_close();
}

static void eu_clicked(uint32_t button) {
    uint32_t i = button - DL_MSG;
    if (!eu_open) return;
    if (i == DL_CLOSE) eu_close();
    else if (i == EU_SAVE || i == EU_RESET) eu_send(i == EU_RESET);
}

// Three handlers that differ only by address (`f` keeps the compiler from making them one)
static volatile int eu_field_clicked;
static void eu_field0(uint32_t button) { eu_field_clicked = (int)button; }
static void eu_field1(uint32_t button) { eu_field_clicked = (int)button + 1; }
static void eu_field2(uint32_t button) { eu_field_clicked = (int)button + 2; }
static const nh_click_fn EU_HANDLERS[EU_NFIELDS] = {eu_field0, eu_field1, eu_field2};

// A field's "text changed" message, as the page's search_msg reads it
static void eu_typed(nh_click_fn handler, void **msg) {
    int f = 0;
    while (f < EU_NFIELDS && EU_HANDLERS[f] != handler) f++;
    if (f == EU_NFIELDS || !eu_open || !is_input_msg(msg)) return;
    const uint8_t *rc = msg[0];
    if (*(const uint64_t *)(rc + 0x10)) return;
    char now[EU_MAX_TEXT + 1];
    const char *p = *(const char *const *)(rc + 0x20);
    size_t len = *(const size_t *)(rc + 0x28), n = 0;
    for (size_t i = 0; i < len && n < EU_MAX_TEXT; i++)
        if ((uint8_t)p[i] >= 0x20 && p[i] != 0x7f) now[n++] = p[i];   // a pasted line break or tab goes
    now[n] = 0;
    eu_text[f] = keep(whole_chars(now));
    rd_redraw(DL_VIEW);
}

// Drawing

// A part of the box: as wide as its inside, `above` and `below` it empty.
static void *eu_part(void *node, float above, float below) {
    void *col = COL(NEW());
    if (above > 0) col = ADD_FIXED(col, DO(FLEX_NONE, F(SIZE, NEW(), above)));
    col = ADD(col, node);
    if (below > 0) col = ADD_FIXED(col, DO(FLEX_NONE, F(SIZE, NEW(), below)));
    cr_put(cr_node_style(&col), DL_S_SIZE, 0, ZOOMED(EU_WIDTH - 2 * EU_PAD));
    void *row = ADD_FIXED(ROW(NEW()), DO(FLEX_NONE, F(NODE_MARGIN_LEFT, col, ZOOMED(EU_PAD))));
    cr_put(cr_node_style(&row), DL_S_SIZE, 0, ZOOMED(EU_WIDTH));
    return row;
}

static void *eu_head(void *style, uint32_t strong, uint32_t faint) {
    void *head = DO(ITEMS_CENTER, GAP(ROW(NEW()), ZOOMED(12)));
    void *face = eu_face[0] ? view_picture(eu_face, 40, 1) : NULL;
    if (face) head = ADD_FIXED(head, DO(FLEX_NONE, DO(OVERFLOW_HIDDEN, F(ROUNDED, face, ZOOMED(20)))));
    uint32_t colour = eu_rgba(eu_text[EU_F_COLOUR]);
    const char *name = eu_text[EU_F_NAME][0] ? eu_text[EU_F_NAME] : eu_who;
    void *words = ADD(GAP(COL(NEW()), ZOOMED(2)), dl_text(name, 40, 5, colour ? colour : strong));
    words = ADD(words, dl_text("Only you see these changes", 60, 15, faint));
    head = ADD(head, F(MIN_W, DO(OVERFLOW_HIDDEN, DO(FLEX_1, words)), 0));
    return ADD_FIXED(head, DO(FLEX_NONE, dl_button(DL_CLOSE, "oncord-edit-x", "", BARE, icon_named("XSmall", 0xffff), style)));
}

static void *eu_field(int f, void *style, uint32_t faint) {
    void *in = f < EU_NFIELDS - eu_shown ? DO(FLEX_NONE, F(SIZE, NEW(), ZOOMED(EU_FIELD_H)))
                                         : view_input(EU_FIELDS[f].input, eu_text[f], EU_FIELDS[f].empty, style);
    return in ? ADD(ADD(GAP(COL(NEW()), ZOOMED(6)), dl_text(EU_FIELDS[f].label, 40, 12, faint)), in) : NULL;
}

static int eu_box(uint8_t *out, void *style) {
    uint32_t strong = *(uint32_t *)((uint8_t *)style + STYLE_TITLE), faint = (strong & ~0xffu) | 0xb0;
    buf div;
    uint8_t *s = dl_div(div);
    if (!s) return -1;
    CALL_OUT((into_any_fn)at(DIV_FLEX_COL), out, div);
    s = *(uint8_t **)(*(uint8_t **)(out + DL_DIV_INTER) + DL_INTER_STYLE);
    s[CR_S_DISPLAY] = 1;
    float bg[4];
    cr_hsla(dl_surface(style), bg);
    memset(s + DL_S_BACKGROUND, 0, 0x48);
    memcpy(s + DL_S_BACKGROUND + 8, bg, sizeof bg);
    for (size_t k = 0; k < 4; k++) cr_put(s, EU_S_RADII + 8 * k, 0, ZOOMED(12));

    if (nh_element(div, "oncord-edit-head", eu_part(eu_head(style, strong, faint), ZOOMED(EU_PAD), ZOOMED(EU_GAP)), eu_clicked)) return -1;
    ((push_fn)at(CHILDREN_PUSH))(out + DL_DIV_CHILDREN, div);
    for (int f = 0; f < EU_NFIELDS; f++) {
        void *field = eu_field(f, style, faint);
        if (!field || nh_element(div, EU_FIELDS[f].element, eu_part(field, 0, ZOOMED(EU_GAP)), EU_HANDLERS[f])) return -1;
        ((push_fn)at(CHILDREN_PUSH))(out + DL_DIV_CHILDREN, div);
    }
    void *row = GAP(ROW(NEW()), ZOOMED(8));
    row = ADD_FIXED(row, DO(FLEX_NONE, dl_button(EU_SAVE, "oncord-edit-save", "Save", BLUE, 0xffff, style)));
    row = ADD_FIXED(row, DO(FLEX_NONE, dl_button(EU_RESET, "oncord-edit-reset", "Undo All Changes", GREY, 0xffff, style)));
    if (nh_element(div, "oncord-edit-buttons", eu_part(row, ZOOMED(4), ZOOMED(EU_PAD)), eu_clicked)) return -1;
    ((push_fn)at(CHILDREN_PUSH))(out + DL_DIV_CHILDREN, div);
    return 0;
}

static void eu_list(struct ov_vec *v, void *window, void **cx) {
    if (!cx || !eu_open || !dl_can_draw()) return;
    int first = !eu_window;
    eu_window = window, eu_app = cx[0];
    if (first) {
        eu_before = eu_focused(window);
        memset(eu_focus_id, 0, sizeof eu_focus_id);
        eu_looks = 0;
        eu_shown = rd_after(EU_STEP_MS, eu_next_field) ? EU_NFIELDS : 1;
    }
    void *style = theme_style(cx[0]);
    buf scrim, box, any;
    uint8_t *s = dl_div(scrim);
    if (!s) return;
    dl_fill(s);
    s[CR_S_DISPLAY] = 1;
    s[CR_S_ALIGN_ITEMS] = 4;   // center
    s[DL_S_JUSTIFY] = 4;
    memset(s + DL_S_BACKGROUND, 0, 0x48);
    cr_put(s, DL_S_BACKGROUND + 16, 0, 0.7f);   // black, 70 %
    if (eu_box(box, style)) {
        eu_open = dl_own = 0;
        return;
    }
    CALL_OUT((into_any_fn)at(DIV_INTO_ANY), any, box);
    ((push_fn)at(CHILDREN_PUSH))(scrim + DL_DIV_CHILDREN, any);
    CALL_OUT((into_any_fn)at(DIV_INTO_ANY), any, scrim);
    if (dl_vec_push(v, any)) eu_open = dl_own = 0;
}

// Escape closes it, Enter saves and Tab goes to the next field. Other keys go to its fields, and to nothing behind it.
static int eu_event(void *window, uint8_t *event, void *app) {
    (void)app;
    if (!eu_open || *(uint32_t *)event != CP_TAG_KEY_DOWN) return 0;
    const char *key = *(const char **)(event + CP_KEY_PTR);
    size_t n = *(size_t *)(event + CP_KEY_LEN);
    if (n == 6 && !memcmp(key, "escape", 6)) eu_close();
    else if (n == 5 && !memcmp(key, "enter", 5)) eu_send(0);
    else if (n == 3 && !memcmp(key, "tab", 3)) eu_tab(event[CP_KEY_SHIFT]);
    else {
        uint64_t now = eu_focused(window);
        if (now && now != eu_before) return 0;
    }
    return CP_SWALLOW;
}

static int eu_name_colour(uint64_t message, int coloured, uint32_t *rgba) {
    (void)coloured;
    uint32_t c = native_on(EU) ? cr_rgb(cr_get(eu_table, message)) : 0;
    if (c) *rgba = c;
    return c != 0;
}

static uint32_t eu_person_colour(uint64_t user) { return native_on(EU) ? cr_rgb(cr_get(eu_table, user)) : 0; }

static void eu_install(const struct native_build *b) {
    static const int need[] = {DIV_FLEX_COL, NODE_MARGIN_LEFT, INPUT_NEW, INPUT_RENDER, INPUT_NODE};
    eu_b = b;
    eu_table = cr_table("native-edit-users.txt");
    cr_reload(eu_table);
    eu_seen = keep(eu_opt("open"));   // from before this start
    if (cr_hook_producer(b, EU_NAME)) fprintf(stderr, "[oncord] " EU ": no name colours in chat\n");
    else cr_chosen_name = eu_name_colour;
    cr_chosen_colour = eu_person_colour;
    int can = B->input_msg_vtable != 0;
    for (size_t i = 0; i < sizeof need / sizeof *need; i++) can &= fits(B, need[i]);
    if (!can || dl_add(b, EU) || ov_on_list(b, DL_OVERLAYS, eu_list) || cp_install(b, eu_event)) {
        fprintf(stderr, "[oncord] " EU ": no window, use its settings\n");
        return;
    }
    nh_on_other(eu_typed);
    rd_on_tick(eu_tick);
    LOG(EU ": its window can open\n");
}

NATIVE_PLUGIN(edit_users, "EditUsers", EU_BUILDS, EU_NFN, CP_NDATA, eu_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&edit_users)
