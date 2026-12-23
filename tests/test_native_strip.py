# SPDX-License-Identifier: GPL-3.0-or-later
"""The night sky on oncord's pages (preload/ui/strip.c): it moves for a while after a click, then rests, and a click in
the sidebar closes what was open (preload/ui/page.c)."""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from native_c import defines, function, run

UI = ROOT / "preload" / "ui"
STRIP = (UI / "strip.c").read_text(encoding="utf-8")
PAGE = (UI / "page.c").read_text(encoding="utf-8")
CODE = (
    "#include <assert.h>\n#include <stdio.h>\n#include <string.h>\n"
    + defines((UI / "ui.h").read_text(encoding="utf-8"), "DRIFT_STEP_MS")
    + "\n"
    + defines(STRIP, "SKY_MS", "SKY_SLOWS_MS", "CLOUDS_TURN")
    + r"""
enum { TAB_ONCORD, TAB_PLUGINS };
static int oncord_tab;
static long long now = 1000, sky_until;
static long long oncord_now_ms(void) { return now; }
static long open_plugin = 3, editing = 2;
static int all_news = 1;
struct plugin { const char *name; int on; };
struct state_table { struct plugin *op; size_t nop; };
static struct plugin option = {"motion", 1};
static struct state_table table = {&option, 1};
static const struct state_table *state_ui(void) { return &table; }
"""
    + "\n".join(function(STRIP, name) for name in ("sky_wake", "sky_still", "sky_left", "clouds_move", "clouds_drift"))
    + "\n"
    + function(PAGE, "page_reset")
    + r"""
static float draw(int times) {   // that many draws, a step apart
    float px = 0;
    for (int i = 0; i < times; i++) now += DRIFT_STEP_MS, px = clouds_drift();
    return px;
}
int main(void) {
    assert(!sky_left());
    float start = draw(5);
    page_reset();
    assert(open_plugin == -1 && editing == -1 && !all_news && sky_left() == SKY_MS);
    float moved = draw(50) - start;
    assert(moved > 45 && moved < 55);   // 10 px a second
    draw(SKY_MS / DRIFT_STEP_MS);
    assert(!sky_left() && draw(1) == draw(50));   // at rest
    sky_wake();
    oncord_tab = TAB_PLUGINS;   // too much to draw again
    assert(draw(1) == draw(50));
    oncord_tab = TAB_ONCORD;
    option.on = 0;   // the switch on General
    sky_wake();
    assert(!sky_left() && draw(1) == draw(50));
    table.nop = 0;   // an older proxy doesn't have it
    assert(sky_left() && draw(1) != draw(50));
    puts("ok");
    return 0;
}
"""
)


def test_sky():
    out = run(CODE)
    assert out is None or out.strip() == "ok", out


def test_a_sidebar_click_starts_the_page_again():
    click = function((UI / "sidebar.c").read_text(encoding="utf-8"), "on_menu_click")
    assert re.search(r"oncord_tab = \(int\)\*tab;\s+page_reset\(\);", click), click


if __name__ == "__main__":
    test_sky()
    test_a_sidebar_click_starts_the_page_again()
    print("strip ok")
