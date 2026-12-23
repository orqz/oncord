# SPDX-License-Identifier: GPL-3.0-or-later
"""chat_bar.h's C with stand-ins for Phoenix: a button that is a switch, the bars it draws again, its colours,
where no button shows, and how many leave room to type."""

import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
src = (ROOT / "preload" / "native" / "chat_bar.h").read_text(encoding="utf-8")


def part(start, end="\n}\n"):
    """The text of src from `start` to the first `end` after it."""
    i = src.index(start)
    return src[i : src.index(end, i) + len(end)]


HARNESS = r"""
#include <stdint.h>
#include <stdio.h>
#include <string.h>
static long long now;
static int file_value, drawn;
static char asked[64];
static long long oncord_now_ms(void) { return now; }
static int native_setting_on(const char *p, const char *k, int def) { (void)p; (void)k; (void)def; return file_value; }
static void panel_request(const char *name, const char *command) { snprintf(asked, sizeof asked, "%s %s", name, command); }
static void notify(void *app, uint32_t lo, uint32_t hi) { drawn++; if (!app) puts("no app"); printf(" %u.%u", lo, hi); }
static void (*rd_notify)(void *, uint32_t, uint32_t) = notify;
static int native_on(const char *name) { return name[0] != '!'; }
PARTS
static int fill_wide(struct chat_button *b) { b->icon = "Bell", b->tip = "Tip"; return 1; }
static int fill_narrow(struct chat_button *b) { b->narrow = 1; return fill_wide(b); }
static int fill_none(struct chat_button *b) { (void)b; return 0; }
static void where(int write, int narrow) {   /* which of the four buttons show */
    uint8_t params[0x40] = {0};
    struct chat_button look;
    params[CB_P_WRITE] = (uint8_t)write, params[CB_P_NARROW] = (uint8_t)narrow;
    printf("write %d narrow %d:", write, narrow);
    for (int i = 0; i < 4; i++) printf(" %d", cb_shows(i, &look, params));
    printf("\n");
}
/* the keyboard goes to `id`, the bar is drawn, and in the end one of our buttons is clicked */
static uint64_t window[CB_WINDOW_FOCUS / 8 + 1];
static void look(struct cb_view *v, uint64_t id) { window[CB_WINDOW_FOCUS / 8] = id; cb_note_focus(v, window); }
static void click(struct cb_view *v, uint64_t id) { look(v, id); cb_focus_back(v, window, NULL); }
static void focus(void *w, const uint64_t *id, void *app) { (void)app; memcpy((uint8_t *)w + CB_WINDOW_FOCUS, id, 8); printf(" to %d", (int)(*id >> 32)); }
#define EL(n) ((uint64_t)(n) << 32 | 1)
int main(void) {
    cb_focus = focus;
    static struct cb_view v;
    click(&v, EL(5)); printf(" nothing before\n");
    look(&v, EL(1)); look(&v, EL(1)); click(&v, EL(5)); click(&v, EL(5)); click(&v, EL(6));
    look(&v, 0); click(&v, EL(6)); look(&v, EL(2)); click(&v, EL(5)); printf("\n");
    cb_focus_back(&v, window, NULL); printf(" still there\n");
    static struct cb_switch s = {"X", "key", 0, 0, 0, 0};
    uint64_t cx[5] = {(uint64_t)(uintptr_t)&s, 7};
    cb_note_view((void **)cx);
    printf("%d", cb_note_view((void **)cx));          /* the same bar has one place */
    for (uint64_t id = 20; id < 27; id++) cx[1] = id, printf("%d", cb_note_view((void **)cx));
    cx[1] = 7, printf(" %d", cb_note_view((void **)cx));
    cx[1] = 30, printf(" %d\n", cb_note_view((void **)cx));   /* a ninth: where the oldest was */
    cb_redraw(); printf(" bars %d\n", drawn);
    printf("on %d\n", cb_switch_on(&s));
    cb_switch_click(&s); printf("%s, shows %d\n", asked, cb_switch_on(&s));
    now = 2000; printf("still %d\n", cb_switch_on(&s));
    now = 9000; printf("nobody answered %d\n", cb_switch_on(&s));
    cb_switch_click(&s); file_value = 1; now = 9500; printf("answered %d", cb_switch_on(&s)); printf(" wanted %d\n", s.wanted);
    cb_switch_tick(&s); drawn = 0; cb_switch_tick(&s); printf(" same: %d\n", drawn);
    file_value = 0; cb_switch_tick(&s); printf(" off by itself: %d\n", drawn);
    cb_buttons[0].name = "Wide", cb_buttons[0].fill = fill_wide;
    cb_buttons[1].name = "Narrow", cb_buttons[1].fill = fill_narrow;
    cb_buttons[2].name = "None", cb_buttons[2].fill = fill_none;
    cb_buttons[3].name = "!Off", cb_buttons[3].fill = fill_narrow;
    where(1, 0), where(1, 1), where(0, 0), where(0, 1);
    /* room to type: off, on, stays in a narrow bar, off, off */
    struct chat_button b[5] = {{0}, {.on = 1}, {.narrow = 1}, {0}, {0}};
    struct { float width; int narrow; } bars[] = {{0, 0}, {1200, 0}, {586, 0}, {545, 0}, {506, 0}, {460, 0}, {441, 1}, {300, 1}};
    for (int i = 0; i < 8; i++) {
        int shown[5] = {1, 1, 1, 0, 1}, room = cb_fit(bars[i].width, bars[i].narrow), n = cb_choose(b, shown, 5, room);
        printf("%g fits %d: %d of them,", bars[i].width, room, n);
        for (int k = 0; k < 5; k++) printf(" %d", shown[k]);
        printf("\n");
    }
    uint32_t c[] = {0xffffffff, 0x000000ff, 0xff000080, 0x0000ffff, 0x5865f2ff};
    for (int i = 0; i < 5; i++) { struct cb_hsla h = cb_hsla(c[i]); printf("%.3f %.3f %.3f %.3f\n", h.h, h.s, h.l, h.a); }
    return 0;
}
"""
EXPECTED = """ nothing before
 to 1 to 1 to 1 to 1 to 2
 still there
01234567 0 1
 7.0 30.0 21.0 22.0 23.0 24.0 25.0 26.0 bars 8
on 0
X on, shows 1
still 1
nobody answered 0
answered 1 wanted 0
 7.0 30.0 21.0 22.0 23.0 24.0 25.0 26.0 same: 0
 7.0 30.0 21.0 22.0 23.0 24.0 25.0 26.0 off by itself: 8
write 1 narrow 0: 1 1 0 0
write 1 narrow 1: 0 1 0 0
write 0 narrow 0: 0 0 0 0
write 0 narrow 1: 0 0 0 0
0 fits 8: 4 of them, 1 1 1 0 1
1200 fits 8: 4 of them, 1 1 1 0 1
586 fits 3: 3 of them, 1 1 1 0 0
545 fits 2: 2 of them, 0 1 1 0 0
506 fits 1: 1 of them, 0 0 1 0 0
460 fits 0: 1 of them, 0 0 1 0 0
441 fits 1: 1 of them, 0 0 1 0 0
300 fits 0: 1 of them, 0 0 1 0 0
0.000 0.000 1.000 1.000
0.000 0.000 0.000 1.000
0.000 1.000 0.500 0.502
0.667 1.000 0.500 1.000
0.653 0.856 0.647 1.000
"""


def test_switch_and_bars():
    cc = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")
    if not cc:
        print("native chat bar: no C compiler, skipped")
        return
    parts = [
        *re.findall(r"^#define CB_(?:MAX|P_\w+) .*$", src, re.M),
        part("struct chat_button {", "};\n"),
        part("typedef int (*cb_fill_fn)", "\n"),
        part("typedef void (*cb_click_fn)", "\n"),
        part("static struct {\n    const char *name;", "cb_buttons[CB_MAX];\n"),
        part("static int cb_shows("),
        *re.findall(r"^#define CB_(?:SIZE|GAP|TAKEN|TAKEN_NARROW|ROOM) .*$", src, re.M),
        part("static int cb_fit("),
        part("static int cb_choose("),
        part("#define CB_WINDOW_FOCUS", "\n"),
        "static void (*cb_focus)(void *window, const uint64_t *id, void *app);",
        part("#define CB_VIEWS", "id[0], id[1]);\n    }\n}\n"),
        part("struct cb_hsla {", "};\n"),
        part("static struct cb_hsla cb_hsla("),
        part("struct cb_switch {", "};\n"),
        part("#define CB_SETTLE_MS", "\n"),
        part("static int cb_switch_on("),
        part("static void cb_switch_click("),
        part("static void cb_switch_tick("),
    ]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        c, exe = pathlib.Path(d, "t.c"), pathlib.Path(d, "t.exe")
        c.write_text(HARNESS.replace("PARTS", "\n".join(parts)), encoding="utf-8")
        subprocess.run([cc, "-O1", "-Wall", "-Wextra", "-Werror", "-o", exe, c], check=True)
        got = subprocess.run([exe], capture_output=True, text=True, check=True).stdout
    assert got == EXPECTED, got


def test_layout():
    """Offsets the drawing relies on stay inside what they are offsets in."""
    n = {k: int(v, 16) for k, v in re.findall(r"^#define (CB_\w+) (0x[0-9a-f]+)", src, re.M)}
    assert n["CB_HOVER"] == n["CB_STYLE_LEN"] and n["CB_CLICK"] + 16 <= 0x6F8
    assert all(v < n["CB_STYLE_LEN"] for k, v in n.items() if k.startswith("CB_S_"))


if __name__ == "__main__":
    test_switch_and_bars()
    test_layout()
    print("native chat bar ok")
    sys.exit(0)
