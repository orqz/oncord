// SPDX-License-Identifier: GPL-3.0-or-later

#define BANNER_HEIGHT 128.0f
#define STRIP_HEIGHT 96.0f
#define SKY_CLOUDS 16         // tiles: wider than the page gets, with the drift
#define CLOUDS_TURN 600.0f    // px until the clouds turn around

// Every draw costs CPU, so the sky moves for a while after a click, then rests.
#define SKY_MS 20000
#define SKY_SLOWS_MS 3000
static long long sky_until;
static void sky_wake(void) { sky_until = oncord_now_ms() + SKY_MS; }
static long long sky_left(void) {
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
static void *view_night(void *front, float height) {
    static const char *const clouds[] = {CLOUD_PICTURES};
    void *sky = DO(FLEX_NONE, ROW(NEW()));
    for (int i = 0; i < SKY_CLOUDS; i++) sky = ADD(sky, view_picture(clouds[i % 4], height, 0));
    float drift = ZOOMED(clouds_drift());
    void *back = DO(FLEX_NONE, ADD(ADD(COL(NEW()), DO(FLEX_1, NEW())), F(NODE_MARGIN_LEFT, sky, -drift)));
    void *night = DO(OVERFLOW_HIDDEN, F(ROUNDED, U(BG, ROW(NEW()), NIGHT), 8));
    front = DO(ITEMS_CENTER, DO(FLEX_1, front));
    return ADD(ADD(night, back), F(NODE_MARGIN_LEFT, front, drift - ZOOMED(SKY_CLOUDS * height)));
}

// The bunnies' names, in the order of BUNNY_FACES
static const char *bunny_face(const char *name) {
    static const char *const names[] = {"party", "think", "hype", "nom", "dance", "confused", "sleep", "cool", "love", "salute"};
    static const char *const faces[] = {BUNNY_FACES};
    for (size_t i = 0; i < sizeof names / sizeof *names; i++)
        if (!strcmp(names[i], name)) return faces[i];
    return faces[0];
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
    words = ADD(words, view_coloured(TITLE_TEXT, title, MOONLIT, style));
    if (line[0]) words = ADD(words, view_coloured(DESC_TEXT, line, MOONLIT_FAINT, style));
    void *left = GAP(DO(ITEMS_CENTER, ROW(NEW())), 12);
    left = ADD(ADD(left, view_picture(bunny_face(bunny), side, sky_left() > 0)), F(MIN_W, DO(FLEX_1, words), 0));
    void *front = GAP(DO(ITEMS_CENTER, DO(FLEX_WRAP, F(PAD, ROW(NEW()), 8))), 12);
    // from 175 % on, a small window has no 260 px
    front = ADD_FIXED(front, F(MIN_W, DO(FLEX_1, left), ZOOMED(zoom > 1.6f ? 180 : 260)));
    if (button) front = ADD_FIXED(front, DO(FLEX_NONE, F(PAD, ADD(ROW(NEW()), button), 8)));
    return view_night(front, STRIP_HEIGHT);
}
