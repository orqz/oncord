# SPDX-License-Identifier: GPL-3.0-or-later
"""QuickCSS: quickcss.css -> native-palette.txt. No network, no Discord."""

import os
import pathlib
import sys
import tempfile
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import remove  # noqa: E402

from parity_common import P, turn_on  # noqa: E402


def test_parity_quick_css():
    Q = P["QuickCSS"]
    # never your real ~/.config/oncord
    tmp = pathlib.Path(tempfile.mkdtemp())
    Q.DIR, Q.CSS, Q.PALETTE = tmp, tmp / "quickcss.css", tmp / "native-palette.txt"

    assert Q.RESTART_NEEDED is False and Q.NAME == "QuickCSS"
    # Phoenix 2.0.101989's palette: 752 tokens, sorted, the binary's order
    assert len(Q.TOKENS) == 752 and Q.TOKENS == sorted(Q.TOKENS) and len(set(Q.TOKENS)) == 752
    assert Q.TOKENS[0] == "activity-timebar-progress-background" and Q.TOKENS[-1] == "white"
    # every alias lands on real tokens
    for var, tokens in Q.ALIASES.items():
        for t in tokens:
            assert t in Q.TOKEN_SET, (var, t)

    # colours
    pc = Q.parse_color
    assert pc("#1e1f22") == 0x1E1F22FF
    assert pc("#abc") == 0xAABBCCFF and pc("#abcd") == 0xAABBCCDD and pc("#11223344") == 0x11223344
    assert pc("#12345") is None and pc("#xyz") is None
    assert pc("rgb(255, 0, 0)") == 0xFF0000FF and pc("rgb(255 0 0 / 50%)") == 0xFF000080
    assert pc("rgba(0,0,255,0.5)") == 0x0000FF80 and pc("rgb(100% 0% 0%)") == 0xFF0000FF
    assert pc("hsl(0 100% 50%)") == 0xFF0000FF and pc("hsl(120deg, 100%, 25%)") == 0x008000FF
    assert pc("hsla(240, 100%, 50%, .25)") == 0x0000FF40 and pc("hsl(0.5turn 100% 50%)") == 0x00FFFFFF
    assert pc("hsl(220 13% 91%)") == 0xE5E7EBFF
    assert pc("rebeccapurple") == 0x663399FF and pc("White") == 0xFFFFFFFF and pc("transparent") == 0
    assert pc("#fff !important") == 0xFFFFFFFF
    for not_a_colour in ("10px", "calc(1px + 2px)", "url(x.png)", "inherit", "var(--x)", "rgb(1, 2)", "hsl(x 1% 1%)"):
        assert pc(not_a_colour) is None, not_a_colour

    # a Vencord-style theme
    css = """
/* a comment: --text-normal: red; */
:root {
  --background-primary: #1e1f22;
  --text-normal: hsl(220 13% 91%);
  --accent: #ff00aa;
  --brand-experiment: var(--accent);
  --font-primary: "gg sans";
  --background-floating: var(--missing, #101010);
  --mystery-colour: #123456;
  --text-muted: calc(1 + 2);
}
.theme-dark { --text-default: rgb(240 240 240); }
"""
    c = Q.compile_css(css)["colors"]
    assert c["background-base-lower"] == 0x1E1F22FF and c["chat-background"] == 0x1E1F22FF
    assert c["background-brand"] == 0xFF00AAFF and c["control-primary-background-default"] == 0xFF00AAFF
    assert c["background-surface-high"] == 0x101010FF  # var() fallback
    assert c["text-default"] == 0xF0F0F0FF  # later wins: --text-default after --text-normal
    # skipped: --text-muted isn't a colour, --accent and --mystery-colour have nowhere to go
    applied = ("background-primary", "text-normal", "brand-experiment", "background-floating", "text-default")
    given = {t for name in applied for t in Q.tokens_for(name)}
    made = set(Q.shades.OVER_CHAT) | set(Q.shades.AS_CHAT) | set(Q.OVER_CHAT)
    assert set(c) == given | made and made <= Q.TOKEN_SET, c
    # what's drawn over the chat goes with it, or with the file's own popups: no grey emoji window
    assert c["background-surface-higher"] == Q.shades.lighter(0x101010FF, 1.5), c
    assert c["panel-bg"] == 0x1E1F22FF and c["background-base-low"] == Q.shades.lighter(0x1E1F22FF, 2)
    c = Q.compile_css("--bg-base-primary: #14172b; --modal-background: #ff0000;")["colors"]
    assert c["background-surface-high"] == Q.shades.lighter(0x14172BFF, 4) and c["modal-background"] == 0xFF0000FF
    assert Q.shades.lighter(0x14172BFF, 0) == 0x14172BFF and Q.shades.lighter(0xFAFAFAFF, 7) == 0xFFFFFFFF
    # only from a chat colour that covers
    for css in ("--background-base-lower: transparent;", "--text-normal: red;", "--background-primary: #0001;"):
        assert not made & Q.compile_css(css)["colors"].keys(), css
    assert Q.compile_css("")["colors"] == {}

    # the web's surfaces land where Phoenix draws them, in any order
    lines = ["--background-primary: #000001;", "--background-secondary: #000002;", "--background-tertiary: #000003;"]
    chat, lists, panel = "background-base-lower", "background-base-lowest", "background-base-low"
    for css in ("".join(lines), "".join(reversed(lines))):
        c = Q.compile_css(css)["colors"]
        assert (c[chat], c[lists], c[panel]) == (0x1FF, 0x2FF, 0x2FF), c
    c = Q.compile_css(lines[0] + lines[2])["colors"]  # no channel list colour: the server list's
    assert c[lists] == 0x3FF and c[panel] == Q.shades.lighter(0x1FF, 2), c
    c = Q.compile_css("--background-secondary-alt: #000004; --channeltextarea-background: #000005;" + lines[1])[
        "colors"
    ]
    assert (c[panel], c["chat-background-default"], c[lists]) == (0x4FF, 0x5FF, 0x2FF), c
    c = Q.compile_css("--background-base-low: #000006; --background-base-lowest: #000007;" + lines[2])["colors"]
    assert (c[panel], c[lists]) == (0x6FF, 0x7FF), c  # Phoenix's own names win over a stand-in

    # variables that lead back to each other are skipped, or give the fallback; the rest still counts
    start = time.monotonic()
    loop = "--a: var(--b) var(--b); --b: var(--a) var(--a); --me: var(--me);"
    c = Q.compile_css(loop + "--text-muted: var(--a); --text-default: var(--b, red); --white: var(--me, #000);")
    assert c["colors"] == {"text-default": 0xFF0000FF, "white": 0x000000FF}, c
    # long chains work, endless ones and values that double each time are skipped
    chain = "".join(f"--v{i}: var(--v{i + 1});" for i in range(100)) + "--v100: blue; --white: var(--v0);"
    assert Q.compile_css(chain)["colors"] == {"white": 0x0000FFFF}
    chain = "--white: var(--v0);" + "".join(f"--v{i}: var(--v{i + 1});" for i in range(5000)) + "--v5000: blue;"
    assert Q.compile_css(chain)["colors"] == {}
    double = "".join(f"--v{i}: var(--v{i + 1}) var(--v{i + 1});" for i in range(60)) + "--v60: blue;"
    assert Q.compile_css(double + "--white: var(--v0); --text-muted: var(--v60);")["colors"] == {
        "text-muted": 0x0000FFFF
    }
    assert time.monotonic() - start < 5

    # the file for the native side: token<TAB>rrggbbaa, in palette order
    text = Q.palette_text({"white": 0xFFFFFFFF, "background-base-low": 0x1E1F22FF})
    assert text == "background-base-low\t1e1f22ff\nwhite\tffffffff\n", text

    # switched on: the file appears with an example that sets nothing
    turn_on("QuickCSS")
    Q.sync()
    assert Q.CSS.exists() and ":root" in Q.CSS.read_text(encoding="utf-8")
    assert Q.compile_css(Q.EXAMPLE)["colors"] == {}
    assert Q.PALETTE.read_text(encoding="utf-8") == ""
    # editing it rewrites the palette
    Q.CSS.write_text(":root { --background-primary: #000; --nope: #fff; }")
    t = time.time_ns() + 10**9
    os.utime(Q.CSS, ns=(t, t))
    Q.sync()
    text = Q.PALETTE.read_text(encoding="utf-8")
    assert "background-base-lower\t000000ff\n" in text and "background-surface-high\t0a0a0aff\n" in text, text
    before = Q.PALETTE.stat().st_mtime_ns
    Q.sync()  # unchanged: not rewritten (the native side redraws Discord when it changes)
    assert Q.PALETTE.stat().st_mtime_ns == before

    # a layer that fails is logged once, and the other colours stay
    import oncord_api

    errors = []
    real_log, Q.log = Q.log, type("Log", (), {"exception": lambda *a: errors.append(a)})
    turn_on("QuickCSS", "ClientTheme")
    layer = oncord_api.palette_layers["ClientTheme"]
    oncord_api.palette_layers["ClientTheme"] = lambda: 1 / 0
    Q.sync()
    Q.sync()
    assert len(errors) == 1 and "chat-background\t000000ff\n" in Q.PALETTE.read_text(encoding="utf-8"), errors
    oncord_api.palette_layers["ClientTheme"] = layer
    Q.log = real_log

    # switched off: the palette is emptied, Phoenix's own colours come back
    turn_on()
    Q.sync()
    assert Q.PALETTE.read_text(encoding="utf-8") == ""

    # the page's button, also while it's off: the path, the file made if missing and never overwritten
    kept = Q.CSS.read_bytes()
    assert Q.open_file() == Q.CSS and Q.CSS.read_bytes() == kept
    remove(Q.CSS)
    assert Q.open_file() == Q.CSS and Q.CSS.read_text(encoding="utf-8") == Q.EXAMPLE
    assert "oncord chat" not in Q.EXAMPLE and Q.PALETTE.read_text(encoding="utf-8") == ""
    print("QuickCSS ok")


if __name__ == "__main__":
    test_parity_quick_css()
