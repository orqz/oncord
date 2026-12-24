# SPDX-License-Identifier: GPL-3.0-or-later
"""Your Colours on the Themes page, and settings of type "color"."""

import json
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
import shades

import backup
import oncord  # noqa: F401
import oncord_native
import plugin_loader
import settings_store
import themes
from plugin_settings import define_settings, read_colour

Q = plugin_loader.find("QuickCSS")
assert str(Q.CSS).startswith(tmp.name) and str(settings_store.CONFIG).startswith(tmp.name)
MINE = "/* mine */ :root { --background-primary: #010203; --text-muted: #040506; }\r\n"


def click(*lines):
    """Clicks on the page, as native-requests.txt has them."""
    oncord_native.REQUESTS.parent.mkdir(parents=True, exist_ok=True)
    oncord_native.REQUESTS.write_text("".join(f"%~colours\t{line}\n" for line in lines), encoding="utf-8")
    assert oncord_native.apply_requests() is True


def shown():
    """{key: value} of the section, as the page gets it."""
    oncord_native.write_state()
    lines = oncord_native.STATE.read_text(encoding="utf-8").splitlines()
    return {f[1]: f[3] for f in (line.split("\t") for line in lines) if f[0] == "%~colours"}


def palette():
    return dict(line.split("\t") for line in Q.PALETTE.read_text(encoding="utf-8").splitlines())


def test_parts():
    assert len(colours.PARTS) == 9
    seen = set()
    for name, text, lead, tokens in colours.PARTS.values():
        assert name and text and lead in tokens and tokens.keys() <= Q.TOKEN_SET, name
        assert not seen & tokens.keys(), name  # one part per token, so the order they're picked in doesn't matter
        seen |= tokens.keys()
    colours._save(dict.fromkeys(colours.PARTS, "2a1f3d"))
    assert colours.tokens().keys() <= Q.TOKEN_SET
    colours._save({})


def test_picking():
    assert not plugin_loader.is_on("QuickCSS")
    first = shown()
    assert first["set"] == "" and first["chat"] == "" and "on" not in first, first
    Q.CSS.write_bytes(MINE.encode())
    click("chat\t#2A1F3D")  # the first one switches QuickCSS on and is there at once
    assert plugin_loader.is_on("QuickCSS") and colours.picked() == {"chat": "2a1f3d"}
    assert palette()["background-base-lower"] == palette()["chat-background"] == "2a1f3dff"  # over the file
    assert palette()["text-muted"] == "040506ff"  # the rest of the file counts
    now = shown()
    assert now["chat"] == "2a1f3d" and now["on"] == "1" and now["text"] == "", now

    assert palette()["background-surface-high"] == f"{shades.lighter(0x2A1F3DFF, 4):08x}"  # emoji, stickers, profiles

    click("text\tfff")
    for bad in ("chat\tred", "chat\t#12345", "chat\t-12345", "chat\t१२३", "nope\t#ffffff", "set\tnope", "nope\t"):
        click(bad)
    assert colours.picked() == {"chat": "2a1f3d", "text": "ffffff"}

    click("chat\t")  # Reset: the file's again
    assert palette()["background-base-lower"] == "010203ff" and shown()["chat"] == ""
    click("set\t")  # Reset all
    assert colours.picked() == {} and "on" not in shown() and plugin_loader.is_on("QuickCSS")
    assert "colours" not in json.dumps(settings_store.settings())
    assert Q.CSS.read_bytes() == MINE.encode()


def test_sets():
    for name, (label, _codes) in colours.SETS.items():
        click(f"set\t{name}")
        assert colours.picked() == colours.set_colours(name) and shown()["set"] == name, label
        c = {part: int(code, 16) for part, code in colours.picked().items()}
        for text, behind, least in (
            ("text", "chat", 7), ("text", "lists", 7), ("text", "panel", 7), ("text", "bar", 7), ("faded", "chat", 4.5),
            ("faded", "lists", 4.5), ("faded", "panel", 4.5), ("faded", "bar", 4), ("links", "chat", 4.5),
            ("mentions", "chat", 4.5),
        ):  # fmt: skip
            assert shades.contrast(c[text], c[behind]) >= least, (label, text, behind)
        assert palette()["control-primary-text-default"] == "ffffffff", label
        # grey buttons are see-through: their words show on what is behind them
        for token in ("text-default", "icon-default", "text-hover", "text-active"):
            assert palette()[f"control-secondary-{token}"] == f"{c['text']:06x}ff", (label, token)
    click("chat\t000000")
    assert shown()["set"] == ""  # changed: no set any more
    click("buttons\tffff00")
    now = palette()
    assert now["control-primary-text-default"] == "111111ff"  # words that show on a light button
    assert now["control-primary-background-hover"] == "d9d900ff"
    click("mentions\tff0000")
    assert palette()["message-mentioned-background-default"] == "ff00001a"  # see-through: the words stay readable


def test_switch():
    click("set\tocean", "on\t0")
    assert not plugin_loader.is_on("QuickCSS") and palette() == {}
    now = shown()
    assert now["on"] == "0" and now["chat"] == "" and now["set"] == "", now  # the squares show Discord's own
    click("text\t")  # a reset leaves it off
    assert not plugin_loader.is_on("QuickCSS")
    click("on\t1")
    assert plugin_loader.is_on("QuickCSS") and palette()["background-base-lower"] == "0f2530ff"


def test_order():
    """ClientTheme, themes, the CSS file, the page."""
    settings_store.edit_settings(
        lambda data: (data["plugins"].update(ClientTheme=True), data["config"].update(ClientTheme={"color": "303030"}))
    )
    themes.oncord_api.palette_layers[themes.LAYER] = themes.colours
    (themes.folder() / "t.css").write_text(":root { --background-secondary: #0a0a0a; --background-primary: #0b0b0b; }")
    themes.set_on("t.css", True)
    click("set\t")
    Q.sync()
    now = palette()
    assert now["background-base-lowest"] == "0a0a0aff" and now["background-base-lower"] == "010203ff"
    click("lists\t#111213")
    assert palette()["background-base-lowest"] == "111213ff"


def test_backup():
    backup._downloads = lambda: pathlib.Path(tmp.name)
    click("set\trose")
    saved = backup.export_settings()
    click("set\t", "chat\t000000")
    ok, text = backup.import_settings(saved)
    assert ok, text
    assert colours.picked() == colours.set_colours("rose") and Q.CSS.read_bytes() == MINE.encode()


def test_broken_settings():
    for config in (
        {},
        {"QuickCSS": 5},
        {"QuickCSS": {"colours": ["chat"]}},
        {"QuickCSS": {"colours": {"chat": 5, "x": "fff"}}},
    ):
        settings_store.edit_settings(lambda data, config=config: data.update(config=config))
        assert colours.picked() == {} and colours.tokens() == {} and shown()["chat"] == "", config
        click("chat\t#123456")
        assert colours.picked() == {"chat": "123456"}, config


def test_setting_type():
    s = define_settings("Test", {"c": {"type": "color", "default": "#ABC"}})
    assert s.get("c") == "aabbcc" and s.set("c", "#2A1F3D") == "2a1f3d" and s.get("c") == "2a1f3d"
    for bad in ("red", "12345", "#gggggg"):
        try:
            s.set("c", bad)
            raise SystemExit(bad)
        except ValueError:
            pass
    assert s.get("c") == "2a1f3d" and s.set("c", "") == "aabbcc"  # Reset
    assert read_colour(" #FfF ") == "ffffff"
    oncord_native.REQUESTS.write_text("%ClientTheme\tcolor\t#2A1F3D\n", encoding="utf-8")
    assert oncord_native.apply_requests() is True
    oncord_native.write_state()
    line = next(
        x for x in oncord_native.STATE.read_text(encoding="utf-8").splitlines() if x.startswith("%ClientTheme\tcolor")
    )
    assert line.split("\t")[2:4] == ["color", "2a1f3d"] and line.endswith("\tdefault=313338"), line


if __name__ == "__main__":
    for test in (
        test_parts,
        test_picking,
        test_sets,
        test_switch,
        test_order,
        test_backup,
        test_broken_settings,
        test_setting_type,
    ):
        test()
    print("colours ok")
