// SPDX-License-Identifier: GPL-3.0-or-later
// SpotifyControls: a small player right above the account row (panel.h), laid out like Vencord's.
// plugin.py writes native-spotify-controls.txt:
//     @title, @artist, @album, @cover (an address), @duration<TAB>ms, @playing and @folded<TAB>1|0
//     @start<TAB>Unix ms the track would have started (while playing)
//     @position<TAB>ms played (while paused)
//     @hide<TAB>Unix ms after which a paused player goes (empty: never)
//     @shuffle<TAB>1|0, @repeat<TAB>off|context|track   known after a click

// A click writes "!SpotifyControls<TAB>panel next" to native-requests.txt, and plugin.py calls
// Spotify. Only a click may do that, never drawing.

#include "../../preload/native/panel.h"
#include "native.addr.h"

static struct cr_table *sc_file;

static long long sc_num(const char *key) {
    const char *v = cr_opt(sc_file, key);
    return v ? (long long)strtoull(v, NULL, 10) : 0;
}

static void sc_mmss(char *out, size_t n, long long ms) {
    long long s = ms / 1000;
    snprintf(out, n, "%lld:%02lld", s / 60, s % 60);
}

// What the player shows, from the last sc_fill (drawing follows it right away).
static struct {
    const char *title, *artist, *album, *cover;
    int folded;                              // one slim line instead of the player
    int playing, shuffle, repeat;            // repeat: 0 off, 1 all, 2 this song
    float done;                              // how much of the song has played, 0 to 1
    char at[24], length[24];
} sc_now;

static uint64_t sc_stamp(uint64_t h, const char *s) {
    for (; s && *s; s++) h = (h ^ (uint8_t)*s) * 0x100000001b3u;
    return (h ^ 0xff) * 0x100000001b3u;      // so "ab", "c" isn't "a", "bc"
}

static void *sc_draw(size_t row, const struct panel_row *r, void *style);

// The arrow folds the player at once; @folded, which plugin.py then writes, counts when it changes.
static int sc_folded, sc_folded_file = -1;

static void sc_fill(struct panel_row *r) {
    cr_reload(sc_file);
    int folded = sc_num("folded") != 0;
    if (folded != sc_folded_file) sc_folded = sc_folded_file = folded;
    const char *title = cr_opt(sc_file, "title"), *artist = cr_opt(sc_file, "artist");
    const char *repeat = cr_opt(sc_file, "repeat");
    if (!title || !*title) return;
    int playing = sc_num("playing") != 0;
    long long duration = sc_num("duration");
    long long pos = playing ? rd_wall_ms() - sc_num("start") : sc_num("position");
    if (pos < 0) pos = 0;
    if (playing && duration && pos > duration + 10000) return;   // ended with nothing after it: stopped
    long long hide = sc_num("hide");
    if (!playing && hide && rd_wall_ms() > hide) return;          // paused for too long
    if (duration && pos > duration) pos = duration;

    sc_now.title = title;
    sc_now.artist = artist;
    sc_now.album = cr_opt(sc_file, "album");
    sc_now.cover = cr_opt(sc_file, "cover");
    sc_now.folded = sc_folded;
    sc_now.playing = playing;
    sc_now.shuffle = sc_num("shuffle") != 0;
    sc_now.repeat = !repeat ? 0 : !strcmp(repeat, "track") ? 2
                                                           : !strcmp(repeat, "context");
    sc_now.done = duration ? (float)(pos / 1000) / (float)(duration / 1000 ? duration / 1000 : 1) : 0;
    if (sc_now.done > 1) sc_now.done = 1;
    sc_mmss(sc_now.at, sizeof sc_now.at, pos);
    sc_mmss(sc_now.length, sizeof sc_now.length, duration);

    r->draw = sc_draw;
    r->stamp = sc_stamp(sc_stamp(sc_stamp(sc_stamp(14695981039346656037u, title), artist), sc_now.album), sc_now.cover);
    // the text shows by itself if the player can't be drawn
    char line[200], fit[108];
    if (artist && *artist) snprintf(line, sizeof line, "%s \xc2\xb7 %s", title, artist);
    else snprintf(line, sizeof line, "%s", title);
    panel_fit(fit, sizeof fit, line, 28);
    if (duration) snprintf(r->text, sizeof r->text, "%s  %s / %s", fit, sc_now.at, sc_now.length);
    else snprintf(r->text, sizeof r->text, "%s", fit);
    r->nbuttons = 6;
    r->label[0] = "Shuffle";
    r->icon[0] = svg_hooked ? SHUFFLE_ICON : NULL;   // without our icons: words, and Phoenix's 10 second ones
    r->on[0] = sc_now.shuffle;
    r->label[1] = "Prev";
    r->icon[1] = svg_hooked ? PREV_ICON : "SkipBackward";
    r->label[2] = playing ? "Pause" : "Play";
    r->icon[2] = playing ? "Pause" : "Play";
    r->label[3] = "Next";
    r->icon[3] = svg_hooked ? NEXT_ICON : "SkipForward";
    r->label[4] = "Repeat";
    r->icon[4] = !svg_hooked ? NULL : sc_now.repeat == 2 ? REPEAT_ONE_ICON
                                                         : REPEAT_ICON;
    r->on[4] = sc_now.repeat != 0;
    r->label[5] = sc_now.folded ? "Show" : "Hide";
    r->icon[5] = sc_now.folded ? "ChevronSmallUp" : "ChevronSmallDown";
    r->small[5] = 1;
    r->small[2] = sc_now.folded;
}

static void sc_click(int button) {
    static const char *const what[] = {"panel shuffle", "panel prev", "panel toggle", "panel next", "panel repeat", "panel fold"};
    if (button == 5) sc_folded = !sc_folded;
    if (button >= 0 && button < 6) panel_request("SpotifyControls", what[button]);
}

// The player. Folded, one line: the song, play / pause, and the arrow that opens it again.

#define SC_COVER 48.0f
#define SC_TITLE_STYLE 3       // Discord's text styles (TEXT_STYLE)
#define SC_SMALL_STYLE 12
#define SC_S_SIZE 0x1e8        // StyleRefinement: width, height (in_app_notices)

static int sc_can_draw(void) {
    static int can = -1;
    static const int need[] = {NODE_NEW, NODE_ADD, NODE_FLEX, NODE_COL, NODE_GAP, BG, PAD, ROUNDED, ITEMS_CENTER, FLEX_1,
        FLEX_NONE, MIN_W, OVERFLOW_HIDDEN, JUSTIFY_CENTER, TEXT_STYLE, TEXT_COLOR, TEXT_SET, NODE_IMAGE, NODE_PUSH, REM};
    if (can < 0) {
        can = cr_node_style != NULL;
        for (size_t i = 0; i < sizeof need / sizeof *need; i++) can &= fits(B, need[i]);
    }
    return can;
}

static void *sc_height(void *node, float px) {
    uint8_t *s = cr_node_style(&node);
    if (s) cr_put(s, SC_S_SIZE + 8, 0, px);
    return node;
}

// One line of text, cut off where the panel ends.
static void *sc_line(const char *s, size_t max, int text_style, uint32_t rgba, float height) {
    char fit[240];
    buf t;
    panel_fit(fit, sizeof fit, s, max);
    text(t, kept(fit));
    void *n = ((text_style_fn)at(TEXT_STYLE))(NEW(), (uint16_t)text_style);
    n = ((text_set_fn)at(TEXT_SET))(((text_color_fn)at(TEXT_COLOR))(n, rgba), t);
    return DO(OVERFLOW_HIDDEN, sc_height(n, ZOOMED(height)));
}

// The image and its node, as in who_reacted (whose types aren't there on every OS).
#define SC_LEAF_SIZE 0xa8
typedef void *(*sc_push_fn)(void *node, void *leaf);
#ifndef __APPLE__
typedef void *(*sc_leaf_fn)(void *out, void *url, float side, uint32_t round);
#endif

static void *sc_cover(const char *url) {
    static uint8_t leaf[SC_LEAF_SIZE + 0x18] __attribute__((aligned(16)));
    uint8_t at_url[24] __attribute__((aligned(8)));
    memset(leaf, 0, sizeof leaf);
    cr_smol(at_url, url);
#ifdef __APPLE__   // the leaf goes where x8 says, see who_reacted
    typedef struct {
        uint8_t b[SC_LEAF_SIZE];
    } leaf_t;
    *(leaf_t *)leaf = ((leaf_t (*)(void *, float, uint32_t))at(NODE_IMAGE))(at_url, SC_COVER, 0);
#else
    ((sc_leaf_fn)at(NODE_IMAGE))(leaf, at_url, SC_COVER, 0);
#endif
    return DO(FLEX_NONE, ((sc_push_fn)at(NODE_PUSH))(NEW(), leaf));
}

// A part of the bar, `grow` of its width.
static void *sc_bar(float grow, uint32_t rgba) {
    void *n = DO(FLEX_1, sc_height(F(ROUNDED, U(BG, NEW(), rgba), 2), 4));
    uint8_t *s = cr_node_style(&n);
    if (s) cr_put(s, CR_S_GROW, 1, grow);
    return n;
}

static void *sc_draw(size_t row, const struct panel_row *r, void *style) {
    if (!sc_can_draw() || !style) return NULL;
    uint32_t strong = *(uint32_t *)((uint8_t *)style + STYLE_TITLE);
    uint32_t faint = (strong & ~0xffu) | 0xb0, track = (strong & ~0xffu) | 0x30;

    void *line = sc_height(U(BG, NEW(), *(uint32_t *)((uint8_t *)style + STYLE_DIVIDER)), 1);

    if (sc_now.folded) {
        char song[200];
        if (sc_now.artist && *sc_now.artist) snprintf(song, sizeof song, "%s \xc2\xb7 %s", sc_now.title, sc_now.artist);
        else snprintf(song, sizeof song, "%s", sc_now.title);
        void *slim = DO(ITEMS_CENTER, GAP(ROW(NEW()), 4));
        slim = ADD(slim, DO(FLEX_1, sc_line(song, 38, SC_SMALL_STYLE, faint, 16)));
        slim = cr_add(cr_add(slim, pn_button(row, 2, r, style)), pn_button(row, 5, r, style));
        return ADD(ADD(COL(NEW()), F(PAD, slim, 6)), line);
    }

    void *names = GAP(COL(NEW()), 0);
    names = ADD(names, sc_line(sc_now.title, 30, SC_TITLE_STYLE, strong, 18));
    if (sc_now.artist && *sc_now.artist) names = ADD(names, sc_line(sc_now.artist, 38, SC_SMALL_STYLE, faint, 16));
    if (sc_now.album && *sc_now.album) names = ADD(names, sc_line(sc_now.album, 38, SC_SMALL_STYLE, faint, 16));
    void *info = DO(ITEMS_CENTER, GAP(ROW(NEW()), 8));
    if (sc_now.cover && *sc_now.cover) info = cr_add(info, sc_cover(sc_now.cover));
    info = ADD(info, DO(OVERFLOW_HIDDEN, DO(FLEX_1, names)));
    info = cr_add(info, pn_button(row, 5, r, style));

    void *player = ADD(GAP(COL(NEW()), 6), info);
    if (sc_num("duration")) {
        void *bar = ROW(NEW());
        if (sc_now.done > 0) bar = ADD(bar, sc_bar(sc_now.done, strong));
        if (sc_now.done < 1) bar = ADD(bar, sc_bar(1 - sc_now.done, track));
        void *times = ADD(ROW(NEW()), sc_line(sc_now.at, 12, SC_SMALL_STYLE, faint, 16));
        times = ADD(times, DO(FLEX_1, NEW()));
        times = ADD(times, sc_line(sc_now.length, 12, SC_SMALL_STYLE, faint, 16));
        player = ADD(ADD(player, bar), times);
    }
    void *buttons = DO(JUSTIFY_CENTER, DO(ITEMS_CENTER, GAP(ROW(NEW()), 4)));
    for (int k = 0; k < 5; k++) buttons = cr_add(buttons, pn_button(row, k, r, style));
    return ADD(ADD(COL(NEW()), F(PAD, ADD(player, buttons), 12)), line);
}

static void sc_install(const struct native_build *b) {
    sc_file = cr_table("native-spotify-controls.txt");
    cr_styles(b, SC_NODE_STYLE);
    if (panel_add(b, "SpotifyControls", sc_fill, sc_click)) fprintf(stderr, "[oncord] SpotifyControls: couldn't get into the user panel, off\n");
    else LOG("SpotifyControls: in the user panel\n");
}

NATIVE_PLUGIN(spotify_controls, "SpotifyControls", SC_BUILDS, SC_NFN, SC_NDATA, sc_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&spotify_controls)
