// SPDX-License-Identifier: GPL-3.0-or-later
// The sky at the top of oncord's pages: General's banner, and the lower strip of the others

#define BANNER_HEIGHT 128.0f
#define STRIP_HEIGHT 104.0f
#define STRIP_CLOUDS 34.0f    // how high its clouds get: white on them is hard to read, so text stays above
#define SKY_CLOUDS 16         // tiles: wider than the page gets, with the drift
#define CLOUDS_TURN 600.0f    // px until the clouds turn around

// Each page's colour. The same in every theme.
#define CLOUDS(a, b, c, d) {OWN_PICTURE(a), OWN_PICTURE(b), OWN_PICTURE(c), OWN_PICTURE(d)}
static const struct {
    uint32_t sky;
    const char *clouds[4];
} SKIES[NTABS] = {
    [TAB_ONCORD] = {0x1d1c5eff, CLOUDS("01", "02", "03", "04")},
    [TAB_PLUGINS] = {0x1473e6ff, CLOUDS("17", "18", "19", "20")},
    [TAB_THEMES] = {0xd6338aff, CLOUDS("21", "22", "23", "24")},
    [TAB_UPDATER] = {0x12805cff, CLOUDS("25", "26", "27", "28")},
    [TAB_BACKUP] = {0xc2560cff, CLOUDS("29", "30", "31", "32")},
};

// Every draw costs CPU, so the sky moves for a while after a click, then rests.
#define SKY_MS 20000
#define SKY_SLOWS_MS 3000
static long long sky_until;
static void sky_wake(void) { sky_until = oncord_now_ms() + SKY_MS; }
// General's switch: off, the pictures never move.
static int sky_still(void) {
    const struct state_table *t = state_ui();
    for (size_t i = 0; i < t->nop; i++)
        if (!strcmp(t->op[i].name, "motion")) return !t->op[i].on;
    return 0;
}
static long long sky_left(void) {
    if (sky_still()) return 0;
    long long left = sky_until - oncord_now_ms();
    return left > 0 ? left : 0;
}
// A draw builds the whole page, too much for all the plugins' cards: there only the bunny moves.
static int clouds_move(void) { return oncord_tab != TAB_PLUGINS; }

// How far the clouds have drifted left, in px: 10 px a second, then back. After a pause they go on
// from where they were.
static float clouds_drift(void) {
    static long long last;
    static float px;
    long long now = oncord_now_ms(), ms = now - last;
    last = now;
    if (ms > 0 && ms <= 3 * DRIFT_STEP_MS && clouds_move()) {
        long long left = sky_left();
        px += (float)ms * 0.01f * (left < SKY_SLOWS_MS ? (float)left / SKY_SLOWS_MS : 1);
    }
    if (px >= 2 * CLOUDS_TURN) px -= 2 * CLOUDS_TURN;
    return px < CLOUDS_TURN ? px : 2 * CLOUDS_TURN - px;
}

// front over the sky, whose clouds are `height` px high and sit at the bottom. It grows with front.
static void *view_sky(void *front, float height) {
    void *sky = DO(FLEX_NONE, ROW(NEW()));
    for (int i = 0; i < SKY_CLOUDS; i++) sky = ADD(sky, view_picture(SKIES[oncord_tab].clouds[i % 4], height, 0));
    float drift = ZOOMED(clouds_drift());
    void *back = DO(FLEX_NONE, ADD(ADD(COL(NEW()), DO(FLEX_1, NEW())), F(NODE_MARGIN_LEFT, sky, -drift)));
    void *all = DO(OVERFLOW_HIDDEN, F(ROUNDED, U(BG, ROW(NEW()), SKIES[oncord_tab].sky), 8));
    front = DO(ITEMS_CENTER, DO(FLEX_1, front));
    return ADD(ADD(all, back), F(NODE_MARGIN_LEFT, front, drift - ZOOMED(SKY_CLOUDS * height)));
}

// The bunnies' names, in the order of BUNNY_FACES
static const char *bunny_face(const char *name) {
    static const char *const names[] = {"party", "think", "hype", "nom", "dance", "confused", "sleep", "cool", "love", "salute"};
    static const char *const faces[] = {BUNNY_FACES};
    for (size_t i = 0; i < sizeof names / sizeof *names; i++)
        if (!strcmp(names[i], name)) return faces[i];
    return faces[0];
}

enum {
    STRIP_TITLE = 9,   // Discord's text styles: 24 px bold, 16 px medium and semibold
    STRIP_LINE = 19,
    STRIP_BUTTON = 3
};
// The strip's button: Discord's white one with its label in the sky's colour. Discord's own label is
// always black, so its button is a wide blank one, cut to the size of ours, which lies over it.
#define BLANK_WIDTH 400.0f
static void *view_strip_button(const char *id, const char *label, int action, void *style) {
    void *blank = ADD(ROW(NEW()), DO(FLEX_1, view_button(id, " ", BRIGHT, NULL, action, style)));
    blank = DO(FLEX_NONE, F(MIN_W, blank, ZOOMED(BLANK_WIDTH)));
    void *words = DO(FLEX_NONE, GAP(DO(ITEMS_CENTER, ROW(NEW())), ZOOMED(16)));
    words = ADD(ADD_FIXED(ADD(words, NEW()), DO(FLEX_NONE, view_styled(label, STRIP_BUTTON, SKIES[oncord_tab].sky))), NEW());
    void *box = DO(OVERFLOW_HIDDEN, F(ROUNDED, ROW(NEW()), 8));
    return ADD_FIXED(ADD_FIXED(box, blank), F(NODE_MARGIN_LEFT, words, -ZOOMED(BLANK_WIDTH)));
}

// The strip: a bunny, a headline over a small line, and a button (or NULL). Without room for it, the
// button goes below.
static void *view_strip(const char *bunny, const char *title, const char *line, void *button, void *style) {
    if (!have_looks() || !fits(B, NODE_MARGIN_LEFT) || !fits(B, NODE_IMAGE) || !fits(B, NODE_PUSH)) {
        void *plain = ADD(GAP(DO(ITEMS_START, COL(NEW())), 8), view_text((node_text_fn)at(TITLE_TEXT), title, style));
        if (line[0]) plain = ADD(plain, DESC(line));
        return button ? ADD(plain, button) : plain;
    }
    // no bigger than at 100 %, to leave zoomed text its room
    float zoom = ZOOMED(1), side = zoom > 1 ? 80 / zoom : 80;
    void *words = GAP(COL(NEW()), 2);
    words = ADD(words, view_styled(title, STRIP_TITLE, WHITE));
    if (line[0]) words = ADD(words, view_styled(line, STRIP_LINE, WHITE));
    words = ADD(words, F(SIZE, NEW(), ZOOMED(STRIP_CLOUDS) - 10));   // with the gap and the padding
    void *left = GAP(DO(ITEMS_CENTER, ROW(NEW())), 12);
    left = ADD(ADD(left, view_picture(bunny_face(bunny), side, sky_left() > 0)), F(MIN_W, DO(FLEX_1, words), 0));
    void *front = GAP(DO(ITEMS_CENTER, DO(FLEX_WRAP, F(PAD, ROW(NEW()), 8))), 12);
    // from 175 % on, a small window has no 260 px
    front = ADD_FIXED(front, F(MIN_W, DO(FLEX_1, left), ZOOMED(zoom > 1.6f ? 180 : 260)));
    if (button) front = ADD_FIXED(front, DO(FLEX_NONE, F(PAD, ADD(ROW(NEW()), button), 8)));
    return view_sky(front, STRIP_HEIGHT);
}
