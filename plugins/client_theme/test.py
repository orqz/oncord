# SPDX-License-Identifier: GPL-3.0-or-later

import os
import pathlib
import sys
import tempfile
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, set_setting, turn_on  # noqa: E402

import oncord  # noqa: E402
import oncord_api


def test_parity_client_theme():
    C, Q = P["ClientTheme"], P["QuickCSS"]
    tmp = pathlib.Path(tempfile.mkdtemp())  # never your real ~/.config/oncord
    Q.DIR, Q.CSS, Q.PALETTE = tmp, tmp / "quickcss.css", tmp / "native-palette.txt"

    assert C.RESTART_NEEDED is False and C.ENABLED_BY_DEFAULT is False
    assert oncord_api.palette_layers["ClientTheme"] is C.colors
    for t in C.STEPS:
        assert t in Q.TOKEN_SET, t

    assert C.parse_base("313338") == C.parse_base("#313338") and C.parse_base("#abc") == C.parse_base("aabbcc")
    for bad in ("", "red", "#12345", "zzzzzz", None):
        assert C.parse_base(bad) is None and C.palette_for(bad) == {}
    p = C.palette_for("313338")
    assert p["chat-background"] == 0x313338FF == p["background-base-low"]  # the base is the chat
    assert all(v & 0xFF == 0xFF for v in p.values())

    def lum(v):
        return sum((v >> s) & 0xFF for s in (24, 16, 8))

    assert lum(p["background-base-lowest"]) < lum(p["background-base-lower"]) < lum(p["background-base-low"])
    assert lum(p["background-base-low"]) < lum(p["background-surface-high"]) < lum(p["border-strong"])
    # the hue follows the base
    purple = C.palette_for("3a2550")
    r, g, b = (
        (purple["background-base-lowest"] >> 24) & 0xFF,
        (purple["background-base-lowest"] >> 16) & 0xFF,
        (purple["background-base-lowest"] >> 8) & 0xFF,
    )
    assert b > r > g, (r, g, b)
    # lightness clamps instead of wrapping
    assert C.palette_for("000000")["background-base-lowest"] == 0x000000FF
    assert C.palette_for("ffffff")["border-strong"] == 0xFFFFFFFF

    def fresh():
        t = time.time_ns() + 10**9
        if Q.CSS.exists():
            os.utime(Q.CSS, ns=(t, t))

    # ClientTheme alone (QuickCSS off): its layer is written, no quickcss.css made
    turn_on("ClientTheme")
    set_setting("ClientTheme", "color", "#3a2550")
    assert C.SETTINGS.get("color") == "#3a2550"
    Q.sync()
    text = Q.PALETTE.read_text(encoding="utf-8")
    assert text == Q.palette_text(C.palette_for("3a2550")) and "chat-background\t" in text, text
    assert not Q.CSS.exists()

    # both on: QuickCSS wins where both set a token, the rest of the layer stays
    turn_on("ClientTheme", "QuickCSS")
    set_setting("ClientTheme", "color", "3a2550")
    Q.CSS.write_text(":root { --background-primary: #010203; --text-normal: #fefefe; }")
    fresh()
    Q.sync()
    lines = dict(line.split("\t") for line in Q.PALETTE.read_text(encoding="utf-8").splitlines())
    assert lines["background-base-low"] == "010203ff" and lines["chat-background"] == "010203ff"  # QuickCSS's
    assert lines["text-default"] == "fefefeff"
    assert (
        lines["background-base-lowest"] == f"{C.palette_for('3a2550')['background-base-lowest']:08x}"
    )  # ClientTheme's
    assert "ClientTheme" in oncord.plugin_command("QuickCSS", "status")

    # a new base colour shows on the next sync (no restart, no file edit)
    set_setting("ClientTheme", "color", "102030")
    Q.sync()
    lines = dict(line.split("\t") for line in Q.PALETTE.read_text(encoding="utf-8").splitlines())
    assert lines["background-base-lowest"] == f"{C.palette_for('102030')['background-base-lowest']:08x}"

    assert "isn't a colour" in oncord.plugin_command("ClientTheme", "nope")
    out = oncord.plugin_command("ClientTheme", "#223344")
    assert "#223344" in out and C.SETTINGS.get("color") == "223344", out

    # ClientTheme off, QuickCSS on: only QuickCSS's colours
    turn_on("QuickCSS")
    fresh()
    Q.sync()
    assert (
        Q.PALETTE.read_text(encoding="utf-8")
        == "background-base-low\t010203ff\nchat-background\t010203ff\ntext-default\tfefefeff\n"
    )
    # both off: empty, Phoenix's own colours
    turn_on()
    Q.sync()
    assert Q.PALETTE.read_text(encoding="utf-8") == ""
    print("ClientTheme ok")


if __name__ == "__main__":
    test_parity_client_theme()
