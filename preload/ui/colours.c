// SPDX-License-Identifier: GPL-3.0-or-later
// The colour picker on oncord's page, made of buttons: Phoenix's own needs state our nodes can't
// hold.
// Our px don't grow with Phoenix's zoom, its buttons and text do, so a colour's height comes from
// its button.

// Page parts used here, from page.c
static long editing;   // the setting whose field or picker is open
static const char *edit_text;
static void *view_input(const char *id, const char *value, const char *placeholder, void *style);
static void *view_buttons(void **b, size_t n);
static int next_choice(const char **p, char *value, size_t vn, char *label, size_t ln);
#ifdef HAVE_THEME_START
static long palette_token(const char *name, size_t n);   // plugins/quick_css/native.c
#endif

#define COLOUR_COLUMNS 12
#define COLOUR_SHADES 7
#define COLOUR_GRID (COLOUR_COLUMNS * (COLOUR_SHADES + 1))   // the last row is greys
#define COLOUR_LEVELS 16                                     // places on the bar of a red, green or blue
static const int COLOUR_STEPS[] = {-10, -1, 1, 10};
#define NCOLOUR_STEPS 4

// The last pick in the open picker, or -1. It wins over the setting's value, which may still be
// older.
static long colour_picked = -1;
static long colour_drawn;              // the colour the open picker shows
static long long colour_changed_at;    // the last pick, see colours_settling

// "#2a1f3d" or "2a1f3d", or -1. No short codes: "#abc" is also half of a longer one being typed.
static long colour_read(const char *s) {
    while (*s == ' ') s++;
    if (*s == '#') s++;
    long rgb = 0;
    for (int i = 0; i < 6; i++, s++) {
        int c = *s | 0x20, d = *s >= '0' && *s <= '9' ? *s - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10
                                                                                        : -1;
        if (d < 0) return -1;
        rgb = rgb << 4 | d;
    }
    while (*s == ' ') s++;
    return *s ? -1 : rgb;
}

static const char *colour_code(long rgb) {
    char s[8];
    snprintf(s, sizeof s, "#%06x", (unsigned)rgb & 0xffffff);
    return keep(s);
}

// A setting's value, else the colour of its "token=...", else its "default=...".
static long colour_now(const struct setting *s, const uint32_t *theme) {
    long rgb = colour_read(s->value);
    if (rgb >= 0) return rgb;
    (void)theme;
#ifdef HAVE_THEME_START
    if (!strncmp(s->choices, "token=", 6)) {
        long i = palette_token(s->choices + 6, strlen(s->choices + 6));
        if (i >= 0) return theme[i] >> 8;
    }
#endif
    rgb = strncmp(s->choices, "default=", 8) ? -1 : colour_read(s->choices + 8);
    return rgb < 0 ? 0x808080 : rgb;
}

// One channel of a hue (0 to 11, 30 degrees apart) at this lightness and saturation, in percent: HSL's own formula.
static int colour_channel(int hue, int light, int sat, int offset) {
    int k = (offset + hue) % 12;
    int up = k - 3 < 9 - k ? k - 3 : 9 - k;
    if (up > 1) up = 1;
    if (up < -1) up = -1;
    int a = sat * (light < 50 ? light : 100 - light);   // of 100 * 100
    return ((light * 100 - a * up) * 255 + 5000) / 10000;
}

// The grid's colours: a hue per column, light to dark, then the greys.
static long colour_in_grid(int n) {
    static const uint8_t light[COLOUR_SHADES] = {88, 72, 58, 45, 32, 21, 13}, sat[COLOUR_SHADES] = {75, 80, 75, 70, 55, 42, 36};
    static const uint8_t grey[COLOUR_COLUMNS] = {255, 224, 196, 164, 132, 102, 77, 58, 43, 32, 20, 0};
    int row = n / COLOUR_COLUMNS, hue = n % COLOUR_COLUMNS;
    if (row >= COLOUR_SHADES) return grey[hue] * 0x10101l;
    int l = light[row], s = sat[row];
    return (long)colour_channel(hue, l, s, 0) << 16 | (long)colour_channel(hue, l, s, 8) << 8 | colour_channel(hue, l, s, 4);
}

// rgb with its channel (0 red, 1 green, 2 blue) at level.
static long colour_with(long rgb, int channel, int level) {
    int at_ = 16 - 8 * channel;
    level = level < 0 ? 0 : level > 255 ? 255
                                        : level;
    return (rgb & ~(0xffl << at_)) | (long)level << at_;
}
static int colour_level(long rgb, int channel) { return (int)(rgb >> (16 - 8 * channel) & 0xff); }

// Contrast below 3 to 1, with squares for the eye's curve
static int colour_hard_to_read(long a, long b) {
    static const int eye[3] = {213, 715, 72};   // of 1000
    long light[2] = {0, 0};
    for (int c = 0; c < 3; c++) {
        light[0] += eye[c] * (long)(colour_level(a, c) * colour_level(a, c));
        light[1] += eye[c] * (long)(colour_level(b, c) * colour_level(b, c));
    }
    long hi = light[0] > light[1] ? light[0] : light[1], lo = light[0] + light[1] - hi, dim = 65025l * 50;
    return hi + dim < 3 * (lo + dim);
}

static void colour_set(size_t i, long rgb) {
    colour_picked = rgb;
    edit_text = NULL;   // the field shows the colour until something is typed
    colour_changed_at = oncord_now_ms();
    set_setting(i, colour_code(rgb));
}

static void colour_open(void) {
    colour_picked = -1;
    edit_text = NULL;
}

// Text typed in the code field. A whole code counts right away.
static void colour_typed(size_t i, const char *t) {
    long rgb = colour_read(t);
    if (rgb >= 0) colour_set(i, rgb);
    edit_text = t;
}

// A click in the open picker (setting i). 0: not one of its buttons.
static int colour_click(size_t i, size_t act) {
    long now = colour_picked >= 0 ? colour_picked : colour_drawn, rgb;
    if (act >= ACT_SWATCH && act < ACT_SWATCH + COLOUR_GRID) rgb = colour_in_grid((int)(act - ACT_SWATCH));
    else if (act >= ACT_STEP && act < ACT_STEP + 3 * NCOLOUR_STEPS) {
        int c = (int)(act - ACT_STEP) / NCOLOUR_STEPS, k = (int)(act - ACT_STEP) % NCOLOUR_STEPS;
        rgb = colour_with(now, c, colour_level(now, c) + COLOUR_STEPS[k]);
    } else if (act >= ACT_LEVEL && act < ACT_LEVEL + 3 * COLOUR_LEVELS) {
        int c = (int)(act - ACT_LEVEL) / COLOUR_LEVELS, k = (int)(act - ACT_LEVEL) % COLOUR_LEVELS;
        rgb = colour_with(now, c, k * 255 / (COLOUR_LEVELS - 1));
    } else return 0;
    colour_set(i, rgb);
    return 1;
}

static int colour_open_now(void) { return editing >= 0 && !strcmp(state_ui()->set[editing].type, "color"); }

static void colour_follow(void) {
    colour_picked = -1;
    if (colour_open_now()) edit_text = NULL;
    colour_changed_at = oncord_now_ms();
}

// Back to Discord's own (a set: all of them).
static void colour_reset(size_t i) {
    colour_follow();
    set_setting(i, "");
}

// Is a pick still on its way through the proxy and back? Then the page is drawn again until it
// shows.
static int colours_settling(void) { return colour_changed_at && oncord_now_ms() - colour_changed_at < 3000; }

static long colour_shown(size_t i, const uint32_t *theme) {
    if (editing == (long)i && colour_picked >= 0) return colour_picked;
    return colour_now(&state_ui()->set[i], theme);
}

// What to say under a colour someone picked that makes text hard to read, or NULL.
static const char *colour_hint(size_t i, const uint32_t *theme) {
    static const struct {
        const char *text, *behind;
    } pairs[] = {{"text", "chat"}, {"faded", "chat"}, {"links", "chat"}, {"mentions", "chat"}, {"text", "bar"}, {"text", "panel"}, {"faded", "panel"}, {"faded", "lists"}};
    const struct state_table *t = state_ui();
    const struct setting *s = &t->set[i];
    if (!s->value[0] || strncmp(s->choices, "token=", 6)) return NULL;
    for (size_t p = 0; p < sizeof pairs / sizeof *pairs; p++) {
        int is_text = !strcmp(s->key, pairs[p].text);
        if (!is_text && strcmp(s->key, pairs[p].behind)) continue;
        const char *other = is_text ? pairs[p].behind : pairs[p].text;
        for (size_t k = 0; k < t->nset; k++)
            if (!strcmp(t->set[k].plugin, s->plugin) && !strcmp(t->set[k].key, other) &&
                (!is_text || editing == (long)i || !t->set[k].value[0]) &&   // once: a picked background says it for its texts
                colour_hard_to_read(colour_shown(i, theme), colour_shown(k, theme))) {
                char line[160];
                snprintf(line, sizeof line, is_text ? "Hard to read on \"%s\". Try a lighter or darker one." : "\"%s\" is hard to read on this. Try a lighter or darker one.", t->set[k].label);
                return keep(whole_chars(line));
            }
    }
    return NULL;
}

// A colour to click: a see-through button on a square. ring: a line around it, for the one in use.
static void *view_colour_button(int size, const char *id, long rgb, int ring, int action, void *style) {
    void *box = F(ROUNDED, U(BG, COL(NEW()), (uint32_t)rgb << 8 | 0xff), size == LARGE ? 8 : 4);
    uint32_t edge = *(uint32_t *)((uint8_t *)style + (ring ? STYLE_TITLE : STYLE_DIVIDER));
    box = U(BORDER_COLOR, DO(BORDER_1, box), edge);
    void *b = view_button_sized(size, id, "", BARE, NULL, action, style);
    if (size == LARGE) return ADD(box, b);
    return ADD(box, ADD(ROW(NEW()), DO(FLEX_1, b)));   // as wide as its box, so all of it takes a click
}

static void *view_colour_line(const char *id, const long *rgb, size_t n, long ring, int action, float gap, void *style) {
    void *r = GAP(ROW(NEW()), gap);
    for (size_t k = 0; k < n; k++) {
        char name[64];
        snprintf(name, sizeof name, "%s-%zu", id, k);
        void *b = view_colour_button(SMALL, ui_str(name), rgb[k], ring == (long)k, action + (int)k, style);
        r = ADD(r, F(MIN_W, DO(FLEX_1, b), 0));
    }
    return r;
}

static void *view_colour_picker(size_t i, long now, void *style) {
    void *p = GAP(COL(NEW()), 12);
    void *grid = GAP(COL(NEW()), 4);
    int found = 0;
    for (int row = 0; row <= COLOUR_SHADES; row++) {
        long rgb[COLOUR_COLUMNS], ring = -1;
        for (int k = 0; k < COLOUR_COLUMNS; k++) {
            rgb[k] = colour_in_grid(row * COLOUR_COLUMNS + k);
            if (rgb[k] == now && !found++) ring = k;
        }
        char id[40];
        snprintf(id, sizeof id, "oncord-colour-%d", row);
        grid = ADD(grid, view_colour_line(id, rgb, COLOUR_COLUMNS, ring, ACT_SWATCH + row * COLOUR_COLUMNS, 4, style));
    }
    p = ADD(p, grid);
    static const char *const NAMES[] = {"Red", "Green", "Blue"}, *const STEPS[] = {"\xe2\x88\x92"
                                                                                   "10",
                                                                     "\xe2\x88\x92"
                                                                     "1",
                                                                     "+1", "+10"};
    for (int c = 0; c < 3; c++) {
        char text_[40], id[40];
        int level = colour_level(now, c);
        snprintf(text_, sizeof text_, "%s: %d", NAMES[c], level);
        void *steps = GAP(ROW(NEW()), 8);
        for (int k = 0; k < NCOLOUR_STEPS; k++) {
            snprintf(id, sizeof id, "oncord-colour-step-%d-%d", c, k);
            steps = ADD(steps, DO(FLEX_NONE, view_button_sized(MEDIUM, ui_str(id), STEPS[k], GREY, NULL, ACT_STEP + c * NCOLOUR_STEPS + k, style)));
        }
        // no room for both: the buttons go below
        void *line = GAP(DO(FLEX_WRAP, DO(ITEMS_CENTER, ROW(NEW()))), 8);
        line = ADD_FIXED(line, F(MIN_W, DO(FLEX_1, view_heading_as(ui_str(text_), SUBHEADING_STYLE, style)), ZOOMED(96)));
        line = ADD_FIXED(line, DO(FLEX_NONE, steps));
        long rgb[COLOUR_LEVELS];
        for (int k = 0; k < COLOUR_LEVELS; k++) rgb[k] = colour_with(now, c, k * 255 / (COLOUR_LEVELS - 1));
        snprintf(id, sizeof id, "oncord-colour-bar-%d", c);
        void *bar = view_colour_line(id, rgb, COLOUR_LEVELS, (level * (COLOUR_LEVELS - 1) + 127) / 255, ACT_LEVEL + c * COLOUR_LEVELS, 0, style);
        p = ADD(p, ADD(ADD(GAP(COL(NEW()), 6), line), bar));
    }
    void *field = view_input("oncord-colour-code", edit_text ? edit_text : colour_code(now), "#2a1f3d", style);
    void *last = GAP(DO(ITEMS_CENTER, ROW(NEW())), 8);
    last = ADD(last, F(MIN_W, DO(FLEX_1, field ? field : DESC(colour_code(now))), 0));
    last = ADD(last, DO(FLEX_NONE, view_button("oncord-colour-done", "Done", BLUE, NULL, ACT_EDIT + (int)i, style)));
    void *code = GAP(COL(NEW()), 6);
    code = ADD(code, view_heading_as("Colour code", SUBHEADING_STYLE, style));
    return ADD(ADD(p, ADD(code, last)), NEW());   // the empty node: a step down to the row below
}

// A setting of type "color": its square, its name, Reset, and the picker while it's open.
static void *view_colour_setting(size_t i, void *style) {
    const struct setting *s = &state_ui()->set[i];
    int open = editing == (long)i;
    long now = colour_shown(i, style);
    char id[160];
    snprintf(id, sizeof id, "oncord-colour-of-%s-%s", s->plugin, s->key);
    void *top = GAP(DO(ITEMS_CENTER, ROW(NEW())), 12);
    top = ADD(top, DO(FLEX_NONE, view_colour_button(LARGE, ui_str(id), now, open, ACT_EDIT + (int)i, style)));
    void *words = F(MIN_W, DO(FLEX_1, GAP(COL(NEW()), 2)), 0);
    words = ADD(words, view_heading_as(s->label, SUBHEADING_STYLE, style));
    const char *hint = colour_hint(i, style);
    if (hint) words = ADD(words, view_coloured(DESC_TEXT, hint, WARN_EDGE | 0xff, style));
    else if (s->desc[0]) words = ADD(words, DESC(s->desc));
    top = ADD(top, words);
    snprintf(id, sizeof id, "oncord-colour-reset-%s-%s", s->plugin, s->key);
    if (i < ACT_COLOUR - ACT_RESET)
        top = ADD(top, DO(FLEX_NONE, view_button_sized(MEDIUM, ui_str(id), "Reset", GREY, NULL, ACT_RESET + (int)i, style)));
    if (!open) return top;
    colour_drawn = now;
    return ADD(ADD(GAP(COL(NEW()), 16), top), view_colour_picker(i, now, style));
}

// Themes: the sets, a small picture of a chat, a row per part (core/colours.py),
// Reset all.
#define COLOURS_PART "~colours"
static long colours_find(const char *key) {
    const struct state_table *t = state_ui();
    for (size_t i = 0; i < t->nset; i++)
        if (!strcmp(t->set[i].plugin, COLOURS_PART) && !strcmp(t->set[i].key, key)) return (long)i;
    return -1;
}

// The first four aren't on the page while a gradient is: what Discord has then
static uint32_t colour_of_part(const char *key, void *style) {
    long i = colours_find(key);
#ifdef HAVE_THEME_START
    static const char *const BEHIND[][2] = {{"chat", "background-base-lower"}, {"lists", "background-base-lowest"}, {"panel", "background-base-low"}, {"bar", "chat-background-default"}};
    for (size_t k = 0; i < 0 && k < sizeof BEHIND / sizeof *BEHIND; k++) {
        long token = strcmp(BEHIND[k][0], key) ? -1 : palette_token(BEHIND[k][1], strlen(BEHIND[k][1]));
        if (token >= 0) return ((const uint32_t *)style)[token] | 0xff;
    }
#endif
    return i < 0 ? 0x808080ff : (uint32_t)colour_shown((size_t)i, style) << 8 | 0xff;
}

// Settings covers the chat, so this shows what a pick does to it.
static void *view_colours_sample(void *style) {
#define PART(key) colour_of_part(key, style)
#define SAID(s, key) view_coloured(DESC_TEXT, s, PART(key), style)
#define PATCH(key, px) F(PAD, U(BG, COL(NEW()), PART(key)), px)
    void *lists = GAP(PATCH("lists", 12), 6);
    lists = ADD(ADD(lists, SAID("# general", "faded")), SAID("# holidays", "text"));
    lists = ADD(lists, F(ROUNDED, ADD(PATCH("panel", 6), SAID("You", "text")), 6));
    void *name = GAP(ROW(NEW()), 8);
    name = ADD(ADD(name, DO(FLEX_NONE, SAID("Anna", "text"))), SAID("Today at 10:24", "faded"));
    void *chat = F(MIN_W, DO(FLEX_1, GAP(PATCH("chat", 12), 6)), ZOOMED(150));
    chat = ADD(ADD(chat, name), SAID("Hello! Your messages look like this.", "text"));
    void *more = GAP(DO(FLEX_WRAP, ROW(NEW())), 8);
    more = ADD(ADD(more, SAID("www.example.com", "links")), SAID("@you", "mentions"));
    chat = ADD(ADD(chat, more), F(ROUNDED, ADD(PATCH("bar", 6), SAID("Message Anna", "faded")), 6));
    // no room for both: the chat goes below
    void *all = U(BG, DO(FLEX_WRAP, ROW(NEW())), PART("lists"));
    all = ADD_FIXED(ADD(all, DO(FLEX_NONE, lists)), chat);
    return DO(OVERFLOW_HIDDEN, F(ROUNDED, U(BORDER_COLOR, DO(BORDER_1, all), *(uint32_t *)((uint8_t *)style + STYLE_DIVIDER)), 8));
#undef PATCH
#undef SAID
#undef PART
}

// A setting of type "select" as a row of buttons, the current one in blue. head: a word before them, or NULL.
static void *view_colour_choices(long set, const char *head, void *style) {
    const struct setting *s = &state_ui()->set[set];
    void *b[12];
    size_t nb = 0;
    const char *c = s->choices;
    char value[64], label[64], id[96];
    while (nb < 12 && next_choice(&c, value, sizeof value, label, sizeof label)) {
        snprintf(id, sizeof id, "oncord-colours-%s-%s", s->key, value);
        b[nb] = view_button_sized(MEDIUM, ui_str(id), ui_str(label), !strcmp(value, s->value) ? BLUE : GREY, NULL, ACT_CHOICE + (int)(set * 16 + (long)nb), style);
        nb++;
    }
    void *row = view_buttons(b, nb);
    if (!head) return row;
    return ADD(ADD(GAP(COL(NEW()), 6), view_heading_as(head, SUBHEADING_STYLE, style)), row);
}

// The colours of the page whose keys do (or don't) start with "gradient"
static size_t view_colour_rows(void **rows, size_t n, size_t most, int gradient, void *style) {
    const struct state_table *t = state_ui();
    for (size_t i = 0; i < t->nset && n < most; i++)
        if (!strcmp(t->set[i].plugin, COLOURS_PART) && !strcmp(t->set[i].type, "color") && (strncmp(t->set[i].key, "gradient", 8) == 0) == gradient)
            rows[n++] = view_colour_setting(i, style);
    return n;
}

// The gradients: ready-made ones, and for the one that's on its direction and colours
static void *view_gradient(void *page, void *style) {
    long set = colours_find("gradient"), angle = colours_find("gradient_angle"), count = colours_find("gradient_count");
    if (set < 0) return page;
    void *sec = ADD(GAP(COL(NEW()), 16), view_colour_choices(set, NULL, style)), *rows[8];
    if (angle >= 0) sec = ADD(sec, view_colour_choices(angle, state_ui()->set[angle].label, style));
    if (count >= 0) sec = ADD(sec, view_colour_choices(count, state_ui()->set[count].label, style));
    size_t n = view_colour_rows(rows, 0, 8, 1, style);
    if (n) sec = ADD(sec, view_group(rows, n));
    return view_next(page, view_section("Gradient", "Colours that blend into each other, behind all of Discord. Only you see it.", sec, style), style);
}

// Adds the sets and the single colours to the page. An older proxy doesn't send them.
static void *view_colours(void *page, void *style) {
    long set = colours_find("set"), on = colours_find("on");
    if (set < 0) return page;
    const struct state_table *t = state_ui();
    void *sets = ADD(GAP(COL(NEW()), 12), view_colour_choices(set, NULL, style));
    page = ADD(page, view_section("Ready-made sets", NULL, ADD(sets, view_colours_sample(style)), style));
    page = view_gradient(page, style);
    void *sec = GAP(COL(NEW()), 12);
    void *rows[20];
    size_t n = 0;
    if (on >= 0) {
        const struct setting *s = &t->set[on];
        struct plugin sw = {.name = s->key, .id = "oncord-colours-on", .desc = s->desc, .label = s->label, .category = "", .on = s->value[0] == '1'};
        rows[n++] = view_switch(&sw, SETTING + (size_t)on, style);
    }
    n = view_colour_rows(rows, n, 20, 0, style);
    sec = ADD(sec, view_group(rows, n));
    if ((size_t)set < ACT_COLOUR - ACT_RESET) {
        void *all = view_button("oncord-colours-reset", "Reset All Colours", GREY, "Refresh", ACT_RESET + (int)set, style);
        sec = ADD(sec, view_buttons(&all, 1));
    }
    return view_next(page, view_section("Single colours", "Click a square to change its colour. What you pick here goes over your themes and CSS file.", sec, style), style);
}
