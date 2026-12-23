# SPDX-License-Identifier: GPL-3.0-or-later
"""The colour picker of oncord's page, compiled on its own (preload/ui/colours.c): codes, the grid, the clicks and what
they send to the proxy, a state file that comes back late, and the hint about text that is hard to read."""

import pathlib
import re
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from native_c import FILES, function, run

UI = ROOT / "preload" / "ui"
SRC = (UI / "colours.c").read_text(encoding="utf-8")
STATE = (ROOT / "preload" / "core" / "state.c").read_text(encoding="utf-8")
NAMES = (
    "colour_read colour_code colour_now colour_channel colour_in_grid colour_with colour_level colour_hard_to_read "
    "colour_set colour_open colour_typed colour_click colour_open_now colour_follow colour_reset colours_settling "
    "colour_shown colour_hint"
).split()

CODE = (
    "#include <string.h>\n#include <stdint.h>\n#include <assert.h>\n#define LOG(...)\n"
    '#pragma GCC diagnostic ignored "-Wunused-variable"\n#pragma GCC diagnostic ignored "-Wunused-but-set-variable"\n'
    + FILES
    + STATE
    + (UI / "ui.h").read_text(encoding="utf-8")
    + "#define HAVE_THEME_START\nstatic long long oncord_now_ms(void) { return 5000; }\nstatic long editing = -1;\nstatic const char *edit_text;\n"
    + "static long palette_token(const char *name, size_t n) { return n == 5 && !memcmp(name, \"tok-\", 4) ? name[4] - '0' : -1; }\n"
    + function((UI / "strings.c").read_text(encoding="utf-8"), "whole_chars")
    + "\n"
    + "\n".join(
        re.findall(r"^(?:#define N?COLOUR_\w+ .*|static const int COLOUR_STEPS.*|static long .*;.*)$", SRC, re.M)
    )
    + "\n"
    + "\n".join(function(SRC, name) for name in NAMES)
    + r"""
static void load(const char *text) {
    FILE *f = fopen(state_path, "wb");
    fputs(text, f);
    fclose(f);
    if (state_file.cur) state_file.cur->mtime.tv_sec = 0;
    load_state();
}
int main(int argc, char **argv) {
    snprintf(state_path, sizeof state_path, "%s", argv[1]);
    snprintf(requests_path, sizeof requests_path, "%s.req", argv[1]);
    static const uint32_t theme[] = {0x1a1a1eff, 0xefeff0ff, 0x96979eff};
    assert(colour_read("#2a1f3d") == 0x2a1f3d && colour_read(" 2A1F3D ") == 0x2a1f3d && colour_read("000000") == 0);
    const char *bad[] = {"", "#", "#abc", "2a1f3", "2a1f3d0", "zzzzzz", "##2a1f3", "2a 1f3d", "-2a1f3", "@@@@@@"};
    for (size_t i = 0; i < sizeof bad / sizeof *bad; i++) assert(colour_read(bad[i]) == -1);
    assert(!strcmp(colour_code(0x000a0b), "#000a0b"));

    // the grid: hues in order, each colour once, black and white at the ends of the greys
    for (int a = 0; a < COLOUR_GRID; a++) {
        assert(colour_in_grid(a) >= 0 && colour_in_grid(a) <= 0xffffff);
        for (int b = 0; b < a; b++) assert(colour_in_grid(a) != colour_in_grid(b));
    }
    assert(colour_in_grid(COLOUR_GRID - 12) == 0xffffff && colour_in_grid(COLOUR_GRID - 1) == 0);
    long red = colour_in_grid(36), green = colour_in_grid(40), blue = colour_in_grid(44);
    assert(colour_level(red, 0) > 180 && colour_level(red, 1) == colour_level(red, 2) && colour_level(red, 1) < 50);
    assert(colour_level(green, 1) > 180 && colour_level(green, 0) < 50 && colour_level(blue, 2) > 180 && colour_level(blue, 0) < 50);
    // every button has a number of its own
    assert(COLOUR_GRID <= ACT_STEP - ACT_SWATCH && 3 * NCOLOUR_STEPS <= ACT_LEVEL - ACT_STEP && 3 * COLOUR_LEVELS <= ACT_END - ACT_LEVEL);

    load("%~colours\tchat\tcolor\t\tChat\t\ttoken=tok-0\n%~colours\ttext\tcolor\t\tText\t\ttoken=tok-1\n"
         "%~colours\tfaded\tcolor\t\tFaded text\t\ttoken=tok-2\n%Tint\tbase\tcolor\t\tBase\t\tdefault=313338\n%~colours\tx\tcolor\t\tX\t\ttoken=gone\n");
    // nothing picked: Discord's colour, a default, or grey for a token this Phoenix lacks
    assert(colour_shown(0, theme) == 0x1a1a1e && colour_shown(3, theme) == 0x313338 && colour_shown(4, theme) == 0x808080);
    assert(!colours_settling());

    // clicks add up while the proxy still writes an earlier one
    editing = 0;
    colour_open();
    colour_drawn = colour_shown(0, theme);
    assert(colour_click(0, ACT_STEP + 3) && colour_shown(0, theme) == 0x241a1e);   // red + 10
    load("%~colours\tchat\tcolor\t1a1a1e\tChat\t\ttoken=tok-0\n%~colours\ttext\tcolor\t\tText\t\ttoken=tok-1\n");
    assert(colour_click(0, ACT_STEP + 2) && colour_shown(0, theme) == 0x251a1e);   // red + 1
    assert(colour_click(0, ACT_STEP + 4) && colour_shown(0, theme) == 0x25101e);   // green - 10
    assert(colour_click(0, ACT_STEP + 8 + 1) && colour_shown(0, theme) == 0x25101d && colours_settling());
    for (int i = 0; i < 4; i++) colour_click(0, ACT_STEP + 4);
    assert(colour_shown(0, theme) == 0x25001d);   // stops at 0
    assert(colour_click(0, ACT_LEVEL + 2 * COLOUR_LEVELS + COLOUR_LEVELS - 1) && colour_shown(0, theme) == 0x2500ff);
    assert(colour_click(0, ACT_LEVEL) && colour_shown(0, theme) == 0x0000ff);
    assert(!colour_click(0, ACT_SWATCH + COLOUR_GRID) && !colour_click(0, ACT_END) && !colour_click(0, ACT_LEVEL + 3 * COLOUR_LEVELS));

    // typing: only a whole code counts, and the field keeps what was typed
    colour_typed(0, "#ffff");
    assert(colour_shown(0, theme) == 0x0000ff && !strcmp(edit_text, "#ffff"));
    colour_typed(0, "FFFFFF");
    assert(colour_shown(0, theme) == 0xffffff && !strcmp(edit_text, "FFFFFF"));

    // white behind Discord's near white text; said once, at what was picked
    assert(colour_hint(0, theme) && strstr(colour_hint(0, theme), "\"Text\" is hard to read") && !colour_hint(1, theme));
    colour_click(0, ACT_SWATCH + COLOUR_GRID - 1);
    assert(!edit_text && !colour_hint(0, theme));
    colour_reset(0);
    assert(colour_shown(0, theme) == 0x1a1a1e && !colour_hint(0, theme));
    editing = 1;
    colour_open();
    colour_click(1, ACT_SWATCH + COLOUR_GRID - 1);
    assert(strstr(colour_hint(1, theme), "Hard to read on \"Chat\"") && !colour_hint(0, theme));
    assert(!colour_hard_to_read(0x96979e, 0x1a1a1e) && !colour_hard_to_read(0, 0xffffff) && colour_hard_to_read(0xffffff, 0xffff00));
    puts("ok");
    return 0;
}
"""
)


def test_native_colours():
    for sanitizer in (None, "address"):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            state = pathlib.Path(d) / "native-state.txt"
            out = run(CODE, state, sanitizer=sanitizer)
            if out is None:
                continue
            assert out.strip() == "ok", out
            sent = (pathlib.Path(d) / "native-state.txt.req").read_text(encoding="utf-8").splitlines()
        assert sent[:2] == ["%~colours\tchat\t#241a1e", "%~colours\tchat\t#251a1e"], sent
        assert "%~colours\tchat\t" in sent and sent[-1] == "%~colours\ttext\t#000000", sent


if __name__ == "__main__":
    test_native_colours()
    print("native colours ok")
