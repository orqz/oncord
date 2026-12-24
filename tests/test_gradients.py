# SPDX-License-Identifier: GPL-3.0-or-later
"""Gradients: in a theme file, picked on the Themes page, and what native-palette.txt says about them."""

import os
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["XDG_CONFIG_HOME"] = os.environ["ONCORD_DATA_DIR"] = tmp.name
os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"
sys.path.insert(0, str(ROOT / "core"))
import colours
import gradients
import shades

import backup
import oncord  # noqa: F401
import oncord_native
import plugin_loader
import settings_store
import themes

Q = plugin_loader.find("QuickCSS")
assert str(Q.CSS).startswith(tmp.name) and str(settings_store.CONFIG).startswith(tmp.name)
CHAT, POPUPS = "background-base-lower", "background-surface-high"
THEME = """:root {
  --deep: #0b3038;
  --background-primary: #102030;
  --text-normal: #eeeeff;
  --oncord-gradient: linear-gradient(135deg, var(--deep), rgb(31, 44, 99) 30%, #43206a);
}"""


def palette():
    return dict(line.split("\t") for line in Q.PALETTE.read_text(encoding="utf-8").splitlines())


def click(*lines):
    oncord_native.REQUESTS.parent.mkdir(parents=True, exist_ok=True)
    oncord_native.REQUESTS.write_text("".join(f"%~colours\t{line}\n" for line in lines), encoding="utf-8")
    assert oncord_native.apply_requests() is True


def shown():
    oncord_native.write_state()
    lines = oncord_native.STATE.read_text(encoding="utf-8").splitlines()
    return {f[1]: f[3] for f in (line.split("\t") for line in lines) if f[0] == "%~colours"}


def test_parse():
    def parse(text):
        return gradients.parse(text, Q.parse_color)

    assert parse("linear-gradient(135deg, #0b3038, #43206a)") == (135, ((0x0B3038, 0), (0x43206A, 100)))
    assert parse("LINEAR-GRADIENT( red, lime 20%, blue )") == (180, ((0xFF0000, 0), (0x00FF00, 20), (0x0000FF, 100)))
    assert (
        parse("linear-gradient(to top right, red, blue)")[0] == 45
        and parse("linear-gradient(-90deg, red, blue)")[0] == 270
    )
    assert (
        parse("linear-gradient(.25turn, red, blue)") is None and parse("linear-gradient(0.25turn, red, blue)")[0] == 90
    )
    assert [at for _rgb, at in parse("linear-gradient(red, red, red 80%, red 10%, red)")[1]] == [0, 40, 80, 80, 100]
    for bad in (
        "",
        "red",
        "linear-gradient()",
        "linear-gradient(red)",
        "linear-gradient(45deg, red)",
        "radial-gradient(red, blue)",
        "linear-gradient(red, url(x.png))",
        "linear-gradient(to middle, red, blue)",
        "linear-gradient(to top bottom, red, blue)",
        "linear-gradient(" + "red, " * 6 + "red)",
        "linear-gradient(red 99999%, blue)",
    ):
        assert parse(bad) is None, bad


def test_layer():
    """Every part has its own colour, text can be read everywhere, whatever the gradient."""
    kinds = [(angle, tuple(int(c, 16) for c in codes.split())) for _name, angle, codes in gradients.SETS.values()]
    kinds += [(0, c) for c in ((0, 0), (0xFFFFFF, 0xFFFFFF), (0, 0xFFFFFF), (0xFFFF00, 0xFF00FF), (0x808080, 0x7F7F7F))]
    for angle, codes in kinds:
        for own in ({}, {"text-default": 0xFFFFFFFF}, {"text-default": 0x000000FF}):
            made = gradients.layer(angle, gradients.spread([[c, None] for c in codes]), dict(own))
            assert {t.removeprefix("@") for t in made} <= Q.TOKEN_SET
            solid = {points: made[token] for token, points in gradients.STEPS.items()}
            assert len(set(solid.values())) == len(solid), codes
            for token in gradients.STEPS:
                for rgb, _at in made["@" + token].stops:
                    assert shades.contrast(made["text-default"] >> 8, rgb) >= 4.4, (codes, own, token, hex(rgb))
                    assert shades.contrast(made["text-muted"] >> 8, rgb) >= 2.9, (codes, own, token, hex(rgb))
    for _name, angle, codes in gradients.SETS.values():  # the ready-made ones are shown as they are
        stops = gradients.spread([[int(c, 16), None] for c in codes.split()])
        assert gradients.layer(angle, stops)["@" + CHAT].stops == stops, codes


def test_theme_file():
    (themes.folder() / "blend.css").write_text(THEME, encoding="utf-8")
    themes.start(changed=lambda: None, interval=3600)
    themes.set_on("blend.css", True)
    Q.sync()
    got = palette()
    assert got["text-default"] == "eeeeffff"
    assert got["@" + CHAT] == "7067 7075 0b3038@0 1f2c63@300 43206a@1000", got
    assert "@" + POPUPS in got and got[POPUPS] != got[CHAT] != "102030ff"
    # a theme on top with its own chat colour: no gradient there any more
    (themes.folder() / "flat.css").write_text("--background-primary: #332211;", encoding="utf-8")
    themes.set_on("flat.css", True)
    Q.sync()
    got = palette()
    assert got[CHAT] == "332211ff" and "@" + CHAT not in got and "@" + POPUPS not in got, got
    themes.set_on("flat.css", False)
    # one that isn't right: the theme's plain colours
    (themes.folder() / "blend.css").write_text(THEME.replace("var(--deep)", "var(--none)"), encoding="utf-8")
    Q.sync()
    got = palette()
    assert got[CHAT] == "102030ff" and not [t for t in got if t[0] == "@"], got
    themes.set_on("blend.css", False)


def test_picking():
    assert shown()["gradient"] == "" and "gradient_angle" not in shown()
    click("set\tforest", "text\tffffff")
    click("gradient\taurora")
    now = shown()
    assert (now["gradient"], now["gradient_angle"], now["gradient_count"], now["gradient3"]) == (
        "aurora",
        "135",
        "3",
        "43206a",
    )
    assert now["set"] == "" and now["text"] == "ffffff" and not set(colours.BEHIND) & now.keys(), now
    assert palette()["@" + CHAT].endswith("0b3038@0 1f2c63@500 43206a@1000")

    click("gradient_angle\t90", "gradient_count\t4", "gradient2\t#101820")
    kept = colours.gradient()
    assert kept["angle"] == 90 and len(kept["colours"]) == 4 and kept["colours"][1] == "101820", kept
    click("gradient2\t", "gradient_count\t2")  # Reset: the set's own
    assert colours.gradient()["colours"] == ["0b3038", "1f2c63"], colours.gradient()
    for bad in (
        "gradient\tnope",
        "gradient_angle\t1",
        "gradient_count\t9",
        "gradient_count\t-1",
        "gradient_count\t\u0663",
    ):
        click(bad)
    click("gradient9\tffffff", "gradient0\tffffff", "gradient1\tred", "gradientx\t")
    assert colours.gradient() == {"set": "aurora", "angle": 90, "colours": ["0b3038", "1f2c63"]}

    # it goes with a backup
    path = backup.export_settings()
    click("gradient\t")
    assert colours.gradient() is None and not [t for t in palette() if t[0] == "@"]
    assert palette()[CHAT] == colours.set_colours("forest")["chat"] + "ff"  # the colours from before are back
    ok, text = backup.import_settings(path)
    assert ok and colours.gradient()["angle"] == 90, text

    click("on\t0")
    assert "@" + CHAT not in palette() and shown()["gradient"] == ""
    click("gradient\tember")  # picking one switches it on again
    assert shown()["on"] == "1" and "@" + CHAT in palette()
    click("set\trose")
    assert colours.gradient() is None and shown()["set"] == "rose"
    click("gradient\tember", "set\t")  # Reset all
    assert colours.gradient() is None and colours.picked() == {}

    for bad in (
        "x",
        {"angle": 90},
        {"angle": 90, "colours": ["red", "blue"]},
        {"angle": 90, "colours": "ab"},
        {"angle": [], "colours": []},
    ):
        colours._save(bad, colours.GRADIENT)
        assert colours.gradient() is None and colours.tokens() == {}, bad


if __name__ == "__main__":
    test_parse()
    test_layer()
    test_theme_file()
    test_picking()
    print("gradients ok")
