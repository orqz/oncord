// SPDX-License-Identifier: GPL-3.0-or-later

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

static void sc_fill(struct panel_row *r) {
    cr_reload(sc_file);
    const char *title = cr_opt(sc_file, "title"), *artist = cr_opt(sc_file, "artist");
    if (!title || !*title) return;
    int playing = sc_num("playing") != 0;
    long long duration = sc_num("duration");
    long long pos = playing ? rd_wall_ms() - sc_num("start") : sc_num("position");
    if (pos < 0) pos = 0;
    if (playing && duration && pos > duration + 10000) return;   // ended with nothing after it: stopped
    long long hide = sc_num("hide");
    if (!playing && hide && rd_wall_ms() > hide) return;          // paused for too long
    if (duration && pos > duration) pos = duration;
    char line[200], fit[200], a[24], d[24];
    if (artist && *artist) snprintf(line, sizeof line, "%s \xc2\xb7 %s", title, artist);
    else snprintf(line, sizeof line, "%s", title);
    panel_fit(fit, sizeof fit, line, 28);
    sc_mmss(a, sizeof a, pos);
    sc_mmss(d, sizeof d, duration);
    if (duration) snprintf(r->text, sizeof r->text, "%s  %s / %s", fit, a, d);
    else snprintf(r->text, sizeof r->text, "%s", fit);
    r->nbuttons = 3;
    r->label[0] = "Prev";
    r->icon[0] = "SkipBackward";
    r->label[1] = playing ? "Pause" : "Play";
    r->icon[1] = playing ? "Pause" : "Play";
    r->label[2] = "Next";
    r->icon[2] = "SkipForward";
}

static void sc_click(int button) {
    static const char *const what[] = {"panel prev", "panel toggle", "panel next"};
    if (button >= 0 && button < 3) panel_request("SpotifyControls", what[button]);
}

static void sc_install(const struct native_build *b) {
    sc_file = cr_table("native-spotify-controls.txt");
    if (panel_add(b, "SpotifyControls", sc_fill, sc_click)) fprintf(stderr, "[oncord] SpotifyControls: couldn't get into the user panel, off\n");
    else LOG("SpotifyControls: in the user panel\n");
}

NATIVE_PLUGIN(spotify_controls, "SpotifyControls", SC_BUILDS, SC_NFN, SC_NDATA, sc_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&spotify_controls)
