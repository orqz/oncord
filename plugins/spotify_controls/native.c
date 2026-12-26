// SPDX-License-Identifier: GPL-3.0-or-later
// SpotifyControls: a small player right above the account row (panel.h), laid out like Vencord's.
// plugin.py writes native-spotify-controls.txt:
//     @title, @artist, @album, @cover (an address), @duration<TAB>ms, @playing and @folded<TAB>1|0
//     @start<TAB>Unix ms the track would have started (while playing)
//     @position<TAB>ms played (while paused)
//     @hide<TAB>Unix ms after which a paused player goes (empty: never)
//     @shuffle<TAB>1|0, @repeat<TAB>off|context|track   known after a click
//     @links<TAB>1 if the song has a page to open, @artists   each artist, a \x1f between two
//     @volume<TAB>0 to 100: the volume slider is open

// A click writes "!SpotifyControls<TAB>panel next" to native-requests.txt, and plugin.py calls
// Spotify. Only a click may do that, never drawing. "panel seek <ms>" is a click in the bar or the
// end of a drag, "panel volume <percent>" the same in the volume slider, "panel open
// title|album|artist <n>" one on a name. The right button: "panel copy ..." on a name, "panel
// volume" on the cover.

#include "../../preload/native/mouse.h"
#include "../../preload/native/panel.h"
#include "../../preload/native/pictures.h"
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

static struct {
    const char *title, *artist, *album, *cover;
    int folded;
    int playing, shuffle, repeat;            // repeat: 0 off, 1 all, 2 this song
    float done;
    int volume;                              // 0 to 100, -1: no slider
    char at[24], length[24];
} sc_now;

// The bar while it's dragged, and after that until plugin.py wrote the new place.
static struct {
    int on;
    float along;
    long long until, was;
    uint64_t song;
} sc_seek;

static struct {
    int on;
    float along;
    long long until, was;
} sc_loud;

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
    if (playing && duration && pos > duration + 10000) return;
    uint64_t song = sc_stamp(14695981039346656037u, title) + (uint64_t)duration;
    if (song != sc_seek.song || sc_num("start") + sc_num("position") != sc_seek.was) sc_seek.until = 0;
    if (song != sc_seek.song) sc_seek.on = 0;
    if (duration && (sc_seek.on || rd_wall_ms() < sc_seek.until)) pos = (long long)(sc_seek.along * (float)duration);
    sc_seek.song = song;
    long long hide = sc_num("hide");
    if (!playing && hide && rd_wall_ms() > hide) return;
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

    const char *volume = cr_opt(sc_file, "volume");
    sc_now.volume = volume && *volume ? (int)sc_num("volume") : -1;
    if (sc_now.volume < 0) sc_loud.on = 0;
    if (sc_now.volume != sc_loud.was) sc_loud.until = 0;
    if (sc_now.volume >= 0 && (sc_loud.on || rd_wall_ms() < sc_loud.until)) sc_now.volume = (int)(sc_loud.along * 100 + 0.5f);

    r->draw = sc_draw;
    r->stamp = sc_stamp(sc_stamp(sc_stamp(sc_stamp(14695981039346656037u, title), artist), sc_now.album), sc_now.cover) + (uint64_t)(sc_now.volume + 1);
    // the text shows by itself if the player can't be drawn
    char line[200], fit[108];
    if (artist && *artist) snprintf(line, sizeof line, "%s \xc2\xb7 %s", title, artist);
    else snprintf(line, sizeof line, "%s", title);
    panel_fit(fit, sizeof fit, line, 28);
    if (duration) snprintf(r->text, sizeof r->text, "%s  %s / %s", fit, sc_now.at, sc_now.length);
    else snprintf(r->text, sizeof r->text, "%s", fit);
    r->nbuttons = 6;
    r->label[0] = "Shuffle";
    r->icon[0] = svg_hooked ? SHUFFLE_ICON : NULL;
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

#define SC_COVER 48.0f
#define SC_TITLE_STYLE 3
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

static void *sc_line(const char *s, size_t max, int text_style, uint32_t rgba, float height) {
    char fit[240];
    buf t;
    panel_fit(fit, sizeof fit, s, max);
    text(t, kept(fit));
    void *n = ((text_style_fn)at(TEXT_STYLE))(NEW(), (uint16_t)text_style);
    n = ((text_set_fn)at(TEXT_SET))(((text_color_fn)at(TEXT_COLOR))(n, rgba), t);
    return DO(OVERFLOW_HIDDEN, sc_height(n, ZOOMED(height)));
}

static void *sc_bar(float grow, uint32_t rgba) {
    void *n = DO(FLEX_1, sc_height(F(ROUNDED, U(BG, NEW(), rgba), 2), 4));
    uint8_t *s = cr_node_style(&n);
    if (s) cr_put(s, CR_S_GROW, 1, grow);
    return n;
}

// Boxes that hear the mouse are drawn after sc_draw, so what they show is copied here.

#define SC_MAX_ARTISTS 8
enum {
    SC_TITLE,
    SC_ALBUM,
    SC_ARTIST,
    SC_NLINKS = SC_ARTIST + SC_MAX_ARTISTS,
    SC_SEEK = SC_NLINKS,
    SC_VOLUME,
    SC_PICTURE
};
enum {
    SC_BAR_ROOM = 16,    // the bar's height for the mouse, of which
    SC_BAR_HEIGHT = 4,   // it draws so much
    SC_THUMB = 12
};
static int sc_boxes;   // boxes can be built and hear the mouse
static struct {
    char name[SC_NLINKS][120];
    int nartists;
    uint32_t strong, faint, track;
    float done, volume;
} sc_shown;
static int sc_over = -1, sc_pressed = -1;   // the link or SC_SEEK under the pointer, the link it went down on

static void sc_hover(int which, const struct ms_event *e) {
    int over = e->over ? which : sc_over == which ? -1
                                                  : sc_over;
    if (over != sc_over) sc_over = over, rd_redraw(PANEL_VIEW);
}

static void sc_ask_name(const char *verb, int which) {
    char what[40];
    if (which < SC_ARTIST) snprintf(what, sizeof what, "panel %s %s", verb, which == SC_TITLE ? "title" : "album");
    else snprintf(what, sizeof what, "panel %s artist %d", verb, which - SC_ARTIST);
    panel_request("SpotifyControls", what);
}

static void sc_link_heard(int which, const struct ms_event *e) {
    if (e->kind == MS_MOVE) sc_hover(which, e);
    else if (e->kind == MS_DOWN) sc_pressed = which;
    else if (e->kind == MS_RIGHT) sc_ask_name("copy", which);
    else if (sc_pressed == which) {
        sc_pressed = -1;
        if (e->over) sc_ask_name("open", which);
    }
}

static void sc_bar_heard(int which, const struct ms_event *e) {
    if (e->kind == MS_MOVE) sc_hover(which, e);
    if (e->kind == MS_DOWN) sc_seek.on = 1;
    else if (!sc_seek.on) return;
    if (e->kind == MS_MOVE && !e->held) sc_seek.on = 0;
    else sc_seek.along = e->along;
    if (e->kind == MS_UP) {
        char what[40];
        long long ms = (long long)(e->along * (float)sc_num("duration"));
        sc_seek.on = 0;
        sc_seek.until = rd_wall_ms() + 1500;
        sc_seek.was = sc_num("start") + sc_num("position");
        snprintf(what, sizeof what, "panel seek %lld", ms);
        panel_request("SpotifyControls", what);
    }
    rd_redraw(PANEL_VIEW);
}

static void sc_volume_heard(int which, const struct ms_event *e) {
    if (e->kind == MS_MOVE) sc_hover(which, e);
    if (e->kind == MS_DOWN) sc_loud.on = 1;
    else if (!sc_loud.on) return;
    if (e->kind == MS_MOVE && !e->held) sc_loud.on = 0;
    else sc_loud.along = e->along;
    if (e->kind == MS_UP) {
        char what[40];
        sc_loud.on = 0;
        sc_loud.until = rd_wall_ms() + 1500;
        sc_loud.was = sc_num("volume");
        snprintf(what, sizeof what, "panel volume %d", (int)(e->along * 100 + 0.5f));
        panel_request("SpotifyControls", what);
    }
    rd_redraw(PANEL_VIEW);
}

static void sc_picture_heard(int which, const struct ms_event *e) {
    (void)which;
    if (e->kind == MS_RIGHT) panel_request("SpotifyControls", "panel volume");
}

static void sc_name(uint8_t *line, int which, uint32_t text_style, uint32_t rgba) {
    static bx_box box;
    uint8_t *s = bx_row(box, 0);
    if (!s) return;
    int over = sc_over == which;
    cr_put(s, CR_S_SHRINK, 1, 0);
    cr_put(s, BX_SIZE + 8, 2, 1);
    bx_border(s, 0, over ? sc_shown.strong : 0);
    bx_side(s, BX_BORDER_WIDTH, BX_BOTTOM, 1);
    s[MS_CURSOR] = MS_HAND;
    bx_text(box, sc_shown.name[which], text_style, over ? sc_shown.strong : rgba);
    ms_listen_both(box, sc_link_heard, which);
    bx_add(line, box);
}

static void sc_names_box(bx_box box, int which) {
    uint8_t *s = bx_row(box, 0);
    if (!s) return;
    cr_put(s, BX_SIZE, 2, 1);
    cr_put(s, BX_SIZE + 8, 2, 1);
    if (which != SC_ARTIST) {
        sc_name(box, which, which == SC_TITLE ? SC_TITLE_STYLE : SC_SMALL_STYLE, which == SC_TITLE ? sc_shown.strong : sc_shown.faint);
        return;
    }
    for (int i = 0; i < sc_shown.nartists; i++) {
        if (i) bx_text(box, ", ", SC_SMALL_STYLE, sc_shown.faint);
        sc_name(box, SC_ARTIST + i, SC_SMALL_STYLE, sc_shown.faint);
    }
}

static void sc_bar_box(bx_box box, int which) {
    static bx_box part;
    uint8_t *s = bx_row(box, 0);
    if (!s) return;
    cr_put(s, BX_SIZE, 2, 1);
    bx_len(s, BX_SIZE + 8, SC_BAR_ROOM);
    s[MS_CURSOR] = MS_HAND;
    int volume = which == SC_VOLUME, thumb = (volume ? sc_loud.on : sc_seek.on) || sc_over == which;
    for (int k = 0; k < 3; k++) {
        if (k == 1 && !thumb) continue;
        uint8_t *p = bx_new(part);
        if (!p) return;
        bx_fill(p, k == 2 ? sc_shown.track : sc_shown.strong);
        bx_len(p, BX_SIZE + 8, k == 1 ? SC_THUMB : SC_BAR_HEIGHT);
        for (int c = 0; c < 4; c++) bx_side(p, BX_RADIUS, c, k == 1 ? SC_THUMB / 2 : 2);
        cr_put(p, CR_S_SHRINK, 1, 0);
        if (k == 0) cr_put(p, BX_SIZE, 2, volume ? sc_shown.volume : sc_shown.done);
        if (k == 1) {
            bx_len(p, BX_SIZE, SC_THUMB);
            bx_side(p, BX_MARGIN, BX_LEFT, -SC_THUMB / 2);
            bx_side(p, BX_MARGIN, BX_RIGHT, -SC_THUMB / 2);
        }
        if (k == 2) cr_put(p, CR_S_GROW, 1, 1);
        bx_add(box, part);
    }
    ms_listen(box, volume ? sc_volume_heard : sc_bar_heard, which);
}

static void sc_picture_box(bx_box box, int which) {
    uint8_t *s = bx_new(box);
    if (!s) return;
    cr_put(s, BX_SIZE, 2, 1);
    cr_put(s, BX_SIZE + 8, 2, 1);
    ms_listen_both(box, sc_picture_heard, which);
}

static void *sc_picture(const char *url) {
    void *cover = pic_node(url, SC_COVER, 0), *ear = sc_boxes ? NEW() : NULL;
    uint8_t *s = ear ? cr_node_style(&ear) : NULL;
    if (!s) return cover;
    s[CR_S_POSITION] = 1;
    for (int k = 0; k < 4; k++) cr_put(s, CR_S_INSET + 8 * (size_t)k, 0, 0);
    ms_node(ear, sc_picture_box, SC_PICTURE);
    return cr_add(cover, ear);
}

// Each cut like its line, together no longer than the panel.
static void sc_copy_names(void) {
    const char *artists = cr_opt(sc_file, "artists");
    size_t left = 38;
    panel_fit(sc_shown.name[SC_TITLE], sizeof sc_shown.name[0], sc_now.title, 30);
    panel_fit(sc_shown.name[SC_ALBUM], sizeof sc_shown.name[0], sc_now.album ? sc_now.album : "", 38);
    sc_shown.nartists = 0;
    while (artists && *artists && left > 2 && sc_shown.nartists < SC_MAX_ARTISTS) {
        char one[200], *fit = sc_shown.name[SC_ARTIST + sc_shown.nartists++];
        size_t n = strcspn(artists, "\x1f"), used = 2;
        snprintf(one, sizeof one, "%.*s", (int)n, artists);
        artists += n + (artists[n] != 0);
        panel_fit(fit, sizeof sc_shown.name[0], one, left);
        for (const char *c = fit; *c; c++) used += (*c & 0xc0) != 0x80;
        left -= used < left ? used : left;
    }
}

static void *sc_links(int which, float height) {
    void *n = DO(OVERFLOW_HIDDEN, sc_height(NEW(), ZOOMED(height)));
    return sc_boxes && sc_num("links") && ms_node(n, sc_names_box, which) ? n : NULL;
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

    sc_shown.strong = strong, sc_shown.faint = faint, sc_shown.track = track, sc_shown.done = sc_now.done;
    sc_copy_names();
    void *names = GAP(COL(NEW()), 0), *link = sc_links(SC_TITLE, 18);
    names = ADD(names, link ? link : sc_line(sc_now.title, 30, SC_TITLE_STYLE, strong, 18));
    if (sc_now.artist && *sc_now.artist) {
        link = sc_shown.nartists ? sc_links(SC_ARTIST, 16) : NULL;
        names = ADD(names, link ? link : sc_line(sc_now.artist, 38, SC_SMALL_STYLE, faint, 16));
    }
    if (sc_now.album && *sc_now.album) {
        link = sc_links(SC_ALBUM, 16);
        names = ADD(names, link ? link : sc_line(sc_now.album, 38, SC_SMALL_STYLE, faint, 16));
    }
    void *info = DO(ITEMS_CENTER, GAP(ROW(NEW()), 8));
    if (sc_now.cover && *sc_now.cover) info = cr_add(info, sc_picture(sc_now.cover));
    info = ADD(info, DO(OVERFLOW_HIDDEN, DO(FLEX_1, names)));
    info = cr_add(info, pn_button(row, 5, r, style));

    void *player = ADD(GAP(COL(NEW()), 6), info);
    if (sc_num("duration")) {
        void *bar = sc_height(NEW(), ZOOMED(SC_BAR_ROOM));
        uint8_t *s = sc_boxes ? cr_node_style(&bar) : NULL;
        if (s && ms_node(bar, sc_bar_box, SC_SEEK)) {
            // it takes no more room than the bar it draws
            bx_side(s, BX_MARGIN, BX_TOP, -(SC_BAR_ROOM - SC_BAR_HEIGHT) / 2.0f);
            bx_side(s, BX_MARGIN, BX_BOTTOM, -(SC_BAR_ROOM - SC_BAR_HEIGHT) / 2.0f);
        } else {
            bar = ROW(NEW());
            if (sc_now.done > 0) bar = ADD(bar, sc_bar(sc_now.done, strong));
            if (sc_now.done < 1) bar = ADD(bar, sc_bar(1 - sc_now.done, track));
        }
        void *times = ADD(ROW(NEW()), sc_line(sc_now.at, 12, SC_SMALL_STYLE, faint, 16));
        times = ADD(times, DO(FLEX_1, NEW()));
        times = ADD(times, sc_line(sc_now.length, 12, SC_SMALL_STYLE, faint, 16));
        player = ADD(ADD(player, bar), times);
    }
    void *buttons = DO(JUSTIFY_CENTER, DO(ITEMS_CENTER, GAP(ROW(NEW()), 4)));
    for (int k = 0; k < 5; k++) buttons = cr_add(buttons, pn_button(row, k, r, style));
    player = ADD(player, buttons);
    if (sc_now.volume >= 0 && sc_boxes) {
        char percent[16];
        snprintf(percent, sizeof percent, "%d%%", sc_now.volume);
        sc_shown.volume = (float)sc_now.volume / 100;
        void *bar = DO(FLEX_1, sc_height(NEW(), ZOOMED(SC_BAR_ROOM)));
        ms_node(bar, sc_bar_box, SC_VOLUME);
        void *loud = ADD(DO(ITEMS_CENTER, GAP(ROW(NEW()), 8)), sc_line("Volume", 12, SC_SMALL_STYLE, faint, 16));
        player = ADD(player, ADD(ADD(loud, bar), sc_line(percent, 12, SC_SMALL_STYLE, faint, 16)));
    }
    return ADD(ADD(COL(NEW()), F(PAD, player, 12)), line);
}

static void sc_install(const struct native_build *b) {
    sc_file = cr_table("native-spotify-controls.txt");
    cr_styles(b, SC_NODE_STYLE);
    sc_boxes = cr_node_style && !bx_use(b, SC_TEXT_NEW, SC_TEXT_INTO_ANY, SC_STYLE_DEBUG) && !ms_use(b, SC_NODE_DATA, SC_NODE_RARE, SC_IS_OVER);
    if (panel_add(b, "SpotifyControls", sc_fill, sc_click)) fprintf(stderr, "[oncord] SpotifyControls: couldn't get into the user panel, off\n");
    else LOG("SpotifyControls: in the user panel\n");
}

NATIVE_PLUGIN(spotify_controls, "SpotifyControls", SC_BUILDS, SC_NFN, SC_NDATA, sc_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&spotify_controls)
