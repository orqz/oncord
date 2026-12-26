# SPDX-License-Identifier: GPL-3.0-or-later
"""The user panel rows' C with stand-ins for Phoenix: CallTimer, SpotifyControls, panel_fit and redraw.h's wait
clamp."""

import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
NATIVE = ROOT / "preload" / "native"


def function(src, name):
    """The text of `static ... name(...) {...}`."""
    m = re.search(r"^static [^\n;]*\b" + re.escape(name) + r"\(", src, re.M)
    assert m, name
    i = src.index("{", m.end())
    depth = 0
    for j in range(i, len(src)):
        depth += {"{": 1, "}": -1}.get(src[j], 0)
        if depth == 0:
            return src[m.start() : j + 1]
    raise AssertionError(name)


panel = (NATIVE / "panel.h").read_text(encoding="utf-8")
redraw = (NATIVE / "redraw.h").read_text(encoding="utf-8")
ct = (NATIVE.parent.parent / "plugins" / "call_timer" / "native.c").read_text(encoding="utf-8")
mouse = (NATIVE / "mouse.h").read_text(encoding="utf-8")
sc = (NATIVE.parent.parent / "plugins" / "spotify_controls" / "native.c").read_text(encoding="utf-8")
svg = (NATIVE.parent / "ui" / "svg.c").read_text(encoding="utf-8")
icons = "\n".join(re.findall(r"^#define (?:PREV|NEXT|SHUFFLE|REPEAT|REPEAT_ONE)_ICON .*", svg, re.M))
event_struct = re.search(r"^enum ms_kind \{.*?^\};\nstruct ms_event \{.*?^\};", mouse, re.M | re.S).group(0) + "\n"
event_struct += re.search(r"^typedef void \(\*ms_hear_fn\).*", mouse, re.M).group(0)
row_struct = re.search(r"^struct panel_row \{.*?^\};", panel, re.M | re.S).group(0)

HARNESS = r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define PANEL_MAX_BUTTONS 6
%(icons)s
#define RD_NO_TIMEOUT 0xffffffffu
%(row_struct)s
%(event_struct)s
#define PANEL_VIEW 0
static int redrawn, over;
static void rd_redraw(int slot) { (void)slot; redrawn++; }
static int ms_is_over(uint64_t id, const void *window) { (void)window; return id == 77 && over; }
struct cr_table { const char *keys[16], *values[16]; };
static struct cr_table file;
static struct cr_table *ct_file = &file, *sc_file = &file;
static long long wall;
static int svg_hooked = 1;
static char asked[64];
static void *sc_draw(size_t row, const struct panel_row *r, void *style) { (void)row; (void)r; (void)style; return NULL; }
static void cr_reload(struct cr_table *t) { (void)t; }
static const char *cr_opt(struct cr_table *t, const char *key) {
    for (int i = 0; i < 16 && t->keys[i]; i++) if (!strcmp(t->keys[i], key)) return t->values[i];
    return NULL;
}
static long long rd_wall_ms(void) { return wall; }
static void panel_request(const char *name, const char *command) { snprintf(asked, sizeof asked, "%%s|%%s", name, command); }
static void set(const char *k, const char *v) {
    int i = 0;
    while (i < 15 && file.keys[i] && strcmp(file.keys[i], k)) i++;
    file.keys[i] = k; file.values[i] = v;
}
%(funcs)s
static void mouse(struct ms_ear ear, float x, uint8_t button, uint32_t phase) {
    struct { uint64_t id; float at[4]; } box = {77, {10, 0, 200, 16}};
    uint8_t event[32] = {0};
    memcpy(event, &x, 4);
    event[ear.kind == MS_MOVE ? MS_HELD : MS_BUTTON] = button;
    ms_heard(&ear, event, phase, (uint8_t *)&box, NULL, NULL);
}
static void show(void (*fill)(struct panel_row *)) {
    struct panel_row r;
    memset(&r, 0, sizeof r);
    fill(&r);
    printf("[%%s]", r.text);
    for (int k = 0; k < r.nbuttons; k++) printf(" %%s/%%s", r.label[k], r.icon[k] ? r.icon[k] : "-"), printf("%%s", r.on[k] ? "*" : "");
    if (r.draw) printf(" %%.2f", sc_now.done);
    printf("\n");
}
int main(void) {
    char out[64];
    /* CallTimer */
    show(ct_fill);                                    /* not in a call: no row */
    set("since", "1000000"); wall = 1000000 + 65000; show(ct_fill);
    wall = 1000000 + 3725000; show(ct_fill);
    set("format", "human"); show(ct_fill);
    wall = 1000000 + 2 * 86400000LL + 5000; show(ct_fill);
    set("format", "stopwatch"); show(ct_fill);
    wall = 0; show(ct_fill);                          /* clock behind: never negative */
    set("since", "");
    /* SpotifyControls */
    set("title", "Lucid Dreams"); set("artist", "Juice WRLD"); set("playing", "1");
    set("start", "1000000"); set("duration", "240000"); set("position", ""); set("hide", "");
    wall = 1065000; show(sc_fill);
    { struct panel_row a = {0}, b = {0}; sc_fill(&a); set("album", "GBGR"); sc_fill(&b); printf("album drawn again: %%d\n", a.stamp != b.stamp); }
    set("shuffle", "1"); set("repeat", "context"); show(sc_fill);
    set("shuffle", "0"); set("repeat", "track"); show(sc_fill); set("repeat", "off");
    wall = 1000000 + 240000 + 20000; show(sc_fill);  /* ended long ago, nothing new: no row */
    set("playing", "0"); set("position", "65000"); set("hide", "2000000"); wall = 1500000; show(sc_fill);
    wall = 2000001; show(sc_fill);                   /* paused for long: gone */
    set("hide", ""); set("title", "A very long song title that goes on and on"); show(sc_fill);
    set("title", ""); show(sc_fill);
    for (int b = -1; b <= 6; b++) { asked[0] = 0; sc_click(b); printf("click %%d:%%s%%s\n", b, asked[0] ? " " : "", asked); }
    /* a press, a drag that leaves the bar (a second box hears the moves too), and the release */
    set("title", "Lucid Dreams"); set("duration", "240000"); set("playing", "1"); set("start", "1000000"); set("position", "0");
    wall = 1065000; show(sc_fill);
    struct ms_ear ears[] = {{sc_bar_heard, SC_SEEK, MS_DOWN}, {sc_bar_heard, SC_SEEK, MS_MOVE}, {sc_bar_heard, SC_SEEK, MS_UP}};
    #define EV(k, x, button, phase) do { mouse(ears[k], x, button, phase); } while (0)
    over = 0; EV(MS_DOWN, 60, 2, 0); printf("press elsewhere %%d\n", sc_seek.on);
    over = 1; EV(MS_DOWN, 60, 3, 0); printf("right button %%d\n", sc_seek.on);
    EV(MS_DOWN, 60, 2, 1); printf("way down %%d\n", sc_seek.on);
    EV(MS_DOWN, 60, 2, 0); show(sc_fill);
    over = 0; EV(MS_MOVE, 160, 2, 1); EV(MS_MOVE, 20, 2, 0); show(sc_fill);
    asked[0] = 0; EV(MS_UP, 500, 2, 1); printf("up:%%s\n", asked); show(sc_fill);
    set("start", "825000"); show(sc_fill);                    /* plugin.py wrote the new place */
    sc_bar_heard(SC_SEEK, &(struct ms_event){.kind = MS_DOWN, .over = 1, .along = 0.5f}); show(sc_fill);
    EV(MS_MOVE, 20, 0xff, 1); printf("let go outside %%d\n", sc_seek.on);
    asked[0] = 0; EV(MS_UP, 60, 2, 1); printf("up:%%s\n", asked);
    sc_bar_heard(SC_SEEK, &(struct ms_event){.kind = MS_DOWN, .over = 1}); set("title", "Another"); show(sc_fill);
    printf("next song %%d\n", sc_seek.on);
    /* links */
    for (int i = 0; i < 3; i++) {
        int which = i == 2 ? SC_ARTIST + 3 : i;
        asked[0] = 0;
        sc_link_heard(which, &(struct ms_event){.kind = MS_DOWN, .over = 1});
        sc_link_heard(which + 1, &(struct ms_event){.kind = MS_UP, .over = 1});
        sc_link_heard(which, &(struct ms_event){.kind = MS_UP, .over = 1});
        printf("link:%%s\n", asked);
    }
    /* the right button: only for boxes that want it */
    asked[0] = 0; over = 1; mouse((struct ms_ear){sc_link_heard, SC_ALBUM, MS_DOWN}, 60, 3, 0); printf("right:%%s\n", asked);
    mouse((struct ms_ear){sc_link_heard, SC_ALBUM, MS_DOWN, 1}, 60, 3, 0); printf("right:%%s\n", asked);
    asked[0] = 0; over = 0; mouse((struct ms_ear){sc_link_heard, SC_ALBUM, MS_DOWN, 1}, 60, 3, 0); printf("right:%%s\n", asked);
    /* the volume slider */
    struct panel_row v = {0};
    set("volume", "40"); sc_fill(&v); printf("volume %%d", sc_now.volume);
    sc_volume_heard(SC_VOLUME, &(struct ms_event){.kind = MS_DOWN, .over = 1, .along = 0.7f}); sc_fill(&v); printf(" %%d", sc_now.volume);
    sc_volume_heard(SC_VOLUME, &(struct ms_event){.kind = MS_UP, .along = 0.75f}); sc_fill(&v); printf(" %%d", sc_now.volume);
    set("volume", "75"); sc_fill(&v); printf(" %%d", sc_now.volume);
    set("volume", ""); sc_fill(&v); printf(" %%d %%s\n", sc_now.volume, asked);
    asked[0] = 0; sc_link_heard(0, &(struct ms_event){.kind = MS_DOWN, .over = 1}); sc_link_heard(0, &(struct ms_event){.kind = MS_UP});
    printf("away:%%s\n", asked);
    redrawn = 0; sc_link_heard(1, &(struct ms_event){.kind = MS_MOVE, .over = 1}); sc_link_heard(0, &(struct ms_event){.kind = MS_MOVE});
    sc_link_heard(1, &(struct ms_event){.kind = MS_MOVE, .over = 1}); printf("hover %%d drawn %%d\n", sc_over, redrawn);
    set("artists", "Tiny Umbrella Club\x1f" "Maple Static\x1f" "The Extremely Long Band Name"); sc_copy_names();
    for (int i = 0; i < sc_shown.nartists; i++) printf("artist [%%s]\n", sc_shown.name[SC_ARTIST + i]);
    /* panel_fit */
    panel_fit(out, sizeof out, "short", 10); printf("fit [%%s]\n", out);
    panel_fit(out, sizeof out, "\xc3\xa9\xc3\xa9\xc3\xa9\xc3\xa9", 2); printf("fit [%%s]\n", out);
    /* forty characters of four bytes don't fit a row's 160: only whole ones */
    char wide[4 * 40 + 1] = "", row[160];
    for (int k = 0; k < 40; k++) memcpy(wide + 4 * k, "\xf0\x9f\x98\x80", 5);
    panel_fit(row, sizeof row, wide, 40); printf("fit %%zu %%d\n", strlen(row), !strcmp(row + strlen(row) - 7, "\xf0\x9f\x98\x80\xe2\x80\xa6"));
    /* the Linux wait: never longer than the next tick */
    uint64_t s; uint32_t n;
    s = 0; n = RD_NO_TIMEOUT; rd_clamp(&s, &n, 1500); printf("clamp %%llu %%u\n", (unsigned long long)s, n);
    s = 0; n = 1000000; rd_clamp(&s, &n, 1500); printf("clamp %%llu %%u\n", (unsigned long long)s, n);
    s = 9; n = 0; rd_clamp(&s, &n, 400); printf("clamp %%llu %%u\n", (unsigned long long)s, n);
    s = 0; n = 5; rd_clamp(&s, &n, -20); printf("clamp %%llu %%u\n", (unsigned long long)s, n);
    return 0;
}
"""

funcs = "\n".join(
    [
        function(panel, "panel_fit"),
        function(redraw, "rd_clamp"),
        function(ct, "ct_format"),
        function(ct, "ct_fill"),
        function(sc, "sc_num"),
        function(sc, "sc_mmss"),
        re.search(r"^static struct \{\n    const char \*title.*?^\} sc_now;", sc, re.M | re.S).group(0),
        function(sc, "sc_stamp"),
        re.search(r"^static struct \{\n    int on;.*?^\} sc_seek;", sc, re.M | re.S).group(0),
        re.search(r"^static struct \{\n    int on;[^}]*\} sc_loud;", sc, re.M).group(0),
        re.search(r"^#define SC_MAX_ARTISTS.*?^\};", sc, re.M | re.S).group(0),
        re.search(r"^static struct \{\n    char name\[.*?^\} sc_shown;", sc, re.M | re.S).group(0),
        re.search(r"^static int sc_over.*?;", sc, re.M).group(0),
        re.search(r"^static int sc_folded.*", sc, re.M).group(0),
        function(sc, "sc_fill"),
        function(sc, "sc_click"),
        function(sc, "sc_hover"),
        function(sc, "sc_ask_name"),
        function(sc, "sc_link_heard"),
        function(sc, "sc_bar_heard"),
        function(sc, "sc_volume_heard"),
        function(sc, "sc_copy_names"),
        "\n".join(re.findall(r"^#define MS_(?:BUTTON|HELD|LEFT|RIGHT_BUTTON|BOUNDS) .*", mouse, re.M)),
        re.search(r"^struct ms_ear \{.*?^\};", mouse, re.M | re.S).group(0),
        function(mouse, "ms_heard"),
    ]
)

EXPECTED = """[]
[In voice for 01:05]
[In voice for 01:02:05]
[In voice for 1h 2m 5s]
[In voice for 2d 0h 0m 5s]
[In voice for 2d 00:00:05]
[In voice for 00:00]
[Lucid Dreams \xc2\xb7 Juice WRLD  1:05 / 4:00] Shuffle/ExperimentalLfg Prev/ExperimentalLootbox Pause/Pause Next/ExperimentalCouch Repeat/ExperimentalLfgLock Hide/ChevronSmallDown 0.27
album drawn again: 1
[Lucid Dreams \xc2\xb7 Juice WRLD  1:05 / 4:00] Shuffle/ExperimentalLfg* Prev/ExperimentalLootbox Pause/Pause Next/ExperimentalCouch Repeat/ExperimentalLfgLock* Hide/ChevronSmallDown 0.27
[Lucid Dreams \xc2\xb7 Juice WRLD  1:05 / 4:00] Shuffle/ExperimentalLfg Prev/ExperimentalLootbox Pause/Pause Next/ExperimentalCouch Repeat/ExperimentalMythic* Hide/ChevronSmallDown 0.27
[]
[Lucid Dreams \xc2\xb7 Juice WRLD  1:05 / 4:00] Shuffle/ExperimentalLfg Prev/ExperimentalLootbox Play/Play Next/ExperimentalCouch Repeat/ExperimentalLfgLock Hide/ChevronSmallDown 0.27
[]
[A very long song title that\xe2\x80\xa6  1:05 / 4:00] Shuffle/ExperimentalLfg Prev/ExperimentalLootbox Play/Play Next/ExperimentalCouch Repeat/ExperimentalLfgLock Hide/ChevronSmallDown 0.27
[]
click -1:
click 0: SpotifyControls|panel shuffle
click 1: SpotifyControls|panel prev
click 2: SpotifyControls|panel toggle
click 3: SpotifyControls|panel next
click 4: SpotifyControls|panel repeat
click 5: SpotifyControls|panel fold
click 6:
[Lucid Dreams \xc2\xb7 Juice WRLD  1:05 / 4:00] Shuffle/ExperimentalLfg Prev/ExperimentalLootbox Pause/Pause Next/ExperimentalCouch Repeat/ExperimentalLfgLock Show/ChevronSmallUp 0.27
press elsewhere 0
right button 0
way down 0
[Lucid Dreams \xc2\xb7 Juice WRLD  1:00 / 4:00] Shuffle/ExperimentalLfg Prev/ExperimentalLootbox Pause/Pause Next/ExperimentalCouch Repeat/ExperimentalLfgLock Show/ChevronSmallUp 0.25
[Lucid Dreams \xc2\xb7 Juice WRLD  3:00 / 4:00] Shuffle/ExperimentalLfg Prev/ExperimentalLootbox Pause/Pause Next/ExperimentalCouch Repeat/ExperimentalLfgLock Show/ChevronSmallUp 0.75
up:SpotifyControls|panel seek 240000
[Lucid Dreams \xc2\xb7 Juice WRLD  4:00 / 4:00] Shuffle/ExperimentalLfg Prev/ExperimentalLootbox Pause/Pause Next/ExperimentalCouch Repeat/ExperimentalLfgLock Show/ChevronSmallUp 1.00
[Lucid Dreams \xc2\xb7 Juice WRLD  4:00 / 4:00] Shuffle/ExperimentalLfg Prev/ExperimentalLootbox Pause/Pause Next/ExperimentalCouch Repeat/ExperimentalLfgLock Show/ChevronSmallUp 1.00
[Lucid Dreams \xc2\xb7 Juice WRLD  2:00 / 4:00] Shuffle/ExperimentalLfg Prev/ExperimentalLootbox Pause/Pause Next/ExperimentalCouch Repeat/ExperimentalLfgLock Show/ChevronSmallUp 0.50
let go outside 0
up:
[Another \xc2\xb7 Juice WRLD  4:00 / 4:00] Shuffle/ExperimentalLfg Prev/ExperimentalLootbox Pause/Pause Next/ExperimentalCouch Repeat/ExperimentalLfgLock Show/ChevronSmallUp 1.00
next song 0
link:SpotifyControls|panel open title
link:SpotifyControls|panel open album
link:SpotifyControls|panel open artist 3
right:
right:SpotifyControls|panel copy album
right:
volume 40 70 75 75 -1 SpotifyControls|panel volume 75
away:
hover 1 drawn 1
artist [Tiny Umbrella Club]
artist [Maple Static]
artist [The\xe2\x80\xa6]
fit [short]
fit [\xc3\xa9\xc3\xa9\xe2\x80\xa6]
fit 159 1
clamp 1 500000000
clamp 0 1000000
clamp 0 400000000
clamp 0 0
""".encode("latin-1")

cc = next((c for c in ("cc", "gcc", "clang") if shutil.which(c)), None)
if not cc:
    print("native panel: no C compiler here, skipped (CI's Linux and macOS runs have one)")
    sys.exit(0)
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    c = pathlib.Path(d) / "panel_test.c"
    exe = pathlib.Path(d) / "panel_test"
    c.write_text(
        HARNESS % {"row_struct": row_struct, "event_struct": event_struct, "funcs": funcs, "icons": icons},
        encoding="utf-8",
    )
    r = subprocess.run(
        [cc, "-std=gnu11", "-Wall", "-Wno-unused-function", "-Wno-format-truncation", "-o", str(exe), str(c)],
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr
    got = subprocess.run([str(exe)], capture_output=True, check=True).stdout.replace(
        b"\r\n", b"\n"
    )  # Windows C runtimes write CRLF
assert got == EXPECTED, "\n" + got.decode("utf-8", "replace")
print("native panel ok")
