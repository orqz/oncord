# SPDX-License-Identifier: GPL-3.0-or-later
"""GameActivityToggle: its setting and the presence it filters."""

import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from native_c import run  # noqa: E402

from parity_common import P, set_setting, turn_on  # noqa: E402

import oncord  # noqa: E402
import oncord_api  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent


def test_parity_game_activity_toggle():
    ga = P["GameActivityToggle"]
    assert ga.DESCRIPTION
    GAME = {"name": "Minecraft", "type": 0}
    SONG = {"name": "Spotify", "type": 2}
    CUSTOM = {"name": "Custom Status", "type": 4, "state": "hi"}

    def pres():
        return {"status": "online", "since": 0, "afk": False, "activities": [GAME, SONG, CUSTOM]}

    resends = []
    oncord_api.hooks["resend_presence"] = lambda: resends.append(1)

    def sends(op, d):
        oncord.apply_send(op, d)
        return d

    turn_on("GameActivityToggle")
    assert sends(3, pres()) == pres(), "on by default, like showCurrentGame"
    set_setting("GameActivityToggle", "showCurrentGame", False)
    assert resends
    assert sends(3, pres())["activities"] == [SONG, CUSTOM]
    assert sends(2, {"token": "x", "presence": pres()})["presence"]["activities"] == [SONG, CUSTOM]
    assert sends(1, {"x": 1}) == {"x": 1}
    set_setting("GameActivityToggle", "showCurrentGame", True)
    assert sends(3, pres()) == pres()
    ga.on_command("off")
    assert sends(3, pres())["activities"] == [SONG, CUSTOM], "a click on the button"
    ga.on_command("on")
    assert sends(3, pres()) == pres()
    ga.on_command("maybe")
    assert ga.SETTINGS.store.showCurrentGame is True
    turn_on()
    print("GameActivityToggle parity ok")


def test_button():
    """The button's look and clicks, with a stand-in for the state file and the clock."""
    src = (HERE / "native.c").read_text(encoding="utf-8")
    logic = re.search(r"#define GAT .*?(?=static void gat_install)", src, re.S)[0]
    out = run(
        r"""
#include <stdio.h>
#include <string.h>
#define CONTROLLER_OFF_ICON "Off"
struct panel_button { const char *icon, *tip, *text; int off; };
static int setting = 1;
static long long now_ms = 1;
static char asked[40];
static int native_setting_on(const char *p, const char *k, int def) { (void)p; (void)k; (void)def; return setting; }
static long long oncord_now_ms(void) { return now_ms; }
static void panel_request(const char *n, const char *c) { snprintf(asked, sizeof asked, "%s %s", n, c); }
"""
        + logic
        + r"""
static void show(const char *when) {
    struct panel_button b = {0};
    gat_fill(&b);
    printf("%s: %s %d %s\n", when, b.icon, b.off, b.text);
}
int main(void) {
    show("on");
    gat_click(); puts(asked); show("clicked");
    setting = 0; show("saved");
    setting = 1; show("changed elsewhere");
    gat_click(); now_ms += 4000; show("not taken");
    setting = 0; gat_click(); puts(asked);
    return 0;
}
"""
    )
    assert out.splitlines() == [
        "on: GameController 0 Game activity on",
        "GameActivityToggle off",
        "clicked: Off 1 Game activity off",
        "saved: Off 1 Game activity off",
        "changed elsewhere: GameController 0 Game activity on",
        "not taken: GameController 0 Game activity on",
        "GameActivityToggle on",
    ], out
    print("GameActivityToggle button ok")


def test_room():
    """The button gets smaller, then has a row of its own, before your name goes."""
    src = (HERE.parents[1] / "preload" / "native" / "panel.h").read_text(encoding="utf-8")
    logic = re.search(r"#define PN_TAKEN .*?(?=static void \*pn_beside_button)", src, re.S)[0]
    out = run(
        r"""
#include <stdint.h>
#include <stdio.h>
#include <string.h>
enum { REM };
typedef float (*rem_fn)(float);
static float zoom = 1;
static float rem(float n) { return n * zoom; }
static void *at(int i) { (void)i; return (void *)rem; }
static int mem_read(void *out, const void *p, size_t n) { memcpy(out, p, n); return 1; }
static int native_on(const char *n) { (void)n; return 1; }
struct panel_button { const char *icon, *tip; int off, small; };
static void fill(struct panel_button *b) { b->icon = "x"; }
static struct { const char *name; void (*fill)(struct panel_button *now); } pn_beside = {"G", fill};
"""
        + logic
        + r"""
static uint8_t window[0x3000];
static void show(float width, float z) {
    float b[4] = {0, 900, width * z, 66 * z};
    struct panel_button now;
    zoom = z;
    memcpy(window + PN_BOUNDS_AT, b, sizeof b);
    pn_measure(window);
    pn_beside_fill(&now, 0);
    int beside = now.icon != NULL, small = now.small;
    pn_beside_fill(&now, 1);
    printf("%s ", beside && now.icon ? "both" : now.icon ? "row" : !beside ? "none" : small ? "small" : "full");
}
int main(void) {
    float widths[] = {264, 311, 312, 339, 340, 374, 0, 1e9f};
    for (int i = 0; i < 8; i++) show(widths[i], 1);
    show(300, 1.5f), show(320, 1.5f), show(374, 1.5f);
    return 0;
}
"""
    )
    assert out.split() == [*"row row small small full full small small row small full".split()], out
    print("GameActivityToggle room ok")


if __name__ == "__main__":
    test_room()
    test_button()
    test_parity_game_activity_toggle()
