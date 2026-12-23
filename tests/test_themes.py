# SPDX-License-Identifier: GPL-3.0-or-later
"""The themes folder: listing, switching, and the colours that reach Phoenix."""

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import remove, temp_xdg, wait_for

temp_xdg("CONFIG")
os.environ["ONCORD_DATA_DIR"] = str(temp_xdg("DATA"))
os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "core"))
import oncord  # noqa: F401
import oncord_api
import paths
import plugin_loader
import settings_store
import themes

Q = plugin_loader.find("QuickCSS")
ASKED = []  # calls of start()'s changed()


def put(name, text):
    path = themes.folder() / name
    path.write_bytes(text if isinstance(text, bytes) else text.encode())
    return path


def fresh():
    for path in themes.folder().iterdir():
        remove(path)
    settings_store.edit_settings(lambda data: (data.clear(), data.update(plugins={})))


def rows():
    return {name: (title, desc, on) for name, title, desc, on in themes.listing()}


def plugin(name, on):
    settings_store.edit_settings(lambda data: data.setdefault("plugins", {}).update({name: on}))


def palette():
    Q.sync()
    return dict(line.split("\t") for line in Q.PALETTE.read_text(encoding="utf-8").splitlines())


def test_listing():
    fresh()
    assert themes.folder() == paths.config_dir() / "themes" and themes.listing() == []
    put("one.theme.css", "/** @name Night\tSky  @description Soft\n * blues. @author Sam */ :root{--text-normal:#fff}")
    put(
        "two.css",
        "\ufeff/**\n * @name Two\n * @invite abc\n * @description Mail me@x.org @home\n */--text-normal:#fff;",
    )
    put("Plain.css", "/* @name Not a header */ --text-normal: red;")
    put("none.theme.css", ".a { color: red } :root { --whatever: #fff }")
    put("notes.txt", "no")
    (themes.folder() / "folder.css").mkdir()
    got = rows()
    (themes.folder() / "folder.css").rmdir()
    assert list(got) == ["none.theme.css", "one.theme.css", "Plain.css", "two.css"]
    assert got["one.theme.css"] == ("Night Sky", "Soft blues, by Sam", False)
    assert got["two.css"] == ("Two", "Mail me@x.org @home", False)
    assert got["Plain.css"] == ("Plain", "", False)
    assert got["none.theme.css"] == ("none", "Uses no colours Discord knows", False)
    for i in range(70):
        put(f"many{i:02}.css", "--text-normal: red;")
    themes.set_on("two.css", True)
    assert len(themes.listing()) == 60 and rows()["two.css"][2]  # one that is on is always there


def test_names():
    fresh()
    put("a  b.css", "--text-normal: red;")
    (paths.config_dir() / "outside.css").write_text("x")
    for bad in ("../outside.css", "..\\outside.css", str(paths.config_dir() / "outside.css"), "", "missing.css", None):
        assert not themes.set_on(bad, True), bad
    assert settings_store.read_settings().get("themes") is None
    assert themes.set_on("a b.css", True) and settings_store.read_settings()["themes"] == ["a  b.css"]
    assert themes.set_on("a  b.css", True) and themes.set_on("a  b.css", False) and themes.enabled() == []
    for bad in (
        "nul.css",
        "a/b.css",
        "c:x.css",
        ".css",
        "a\n.css",
        "x.css ",
        "a.txt",
        "\ud800.css",
        "x" * 300 + ".css",
        3,
    ):
        assert not themes.safe_name(bad), bad
    settings_store.edit_settings(lambda data: data.update(themes="odd"))
    assert themes.enabled() == [] and themes.set_on("a  b.css", True) and themes.enabled() == ["a  b.css"]


def test_bad_files():
    fresh()
    put("big.css", b"--text-normal: red;" + b" " * themes.MAX_BYTES)
    put("bytes.css", b"\xff\xfe\x00 } --text-normal: #010203; \xe9")
    put("empty.css", b"")
    put("circle.css", "--a: x var(--b); --b: y var(--a); --text-normal: var(--a); --text-muted: #040506;")
    put(
        "bomb.css",
        "--l0: #fff;"
        + "".join(f"--l{i}: " + f"var(--l{i - 1}) " * 9 + ";" for i in range(1, 10))
        + "--text-normal: var(--l9); --text-muted: #040506;",
    )
    put("dashes.css", "-" * 900_000)
    put("comments.css", "/*" * 450_000)
    put("import.css", '@import url("https://example.invalid/x.css"); --text-muted: url(https://example.invalid/y);')
    began = time.monotonic()
    for name in themes.files():
        themes.set_on(name, True)
    got = rows()
    colours = themes.colours()
    assert time.monotonic() - began < 20, "a hostile file takes too long"
    assert len(got) == 8 and got["big.css"][1].startswith("Too big")
    assert got["import.css"][1] == themes.NO_COLOURS
    assert colours["text-default"] == 0x010203FF and colours["text-muted"] == 0x040506FF
    good = put("vars.css", "--h: 0; --text-normal: hsl(var(--h) 100% 50% / var(--none, 1));")
    assert themes._theme(good.name)[2]["text-default"] == 0xFF0000FF  # ordinary variables still work


def test_cache():
    fresh()
    path = put("a.css", "--text-normal: red;")
    old = time.time_ns() - 60 * 10**9
    os.utime(path, ns=(old, old))
    themes.listing()
    parse, calls = themes._parse, []
    themes._parse = lambda *args: calls.append(args) or parse(*args)
    try:
        for _ in range(5):
            themes.listing()
        assert not calls
        put("a.css", "--text-normal: blue;")
        themes.listing()
        assert len(calls) == 1
    finally:
        themes._parse = parse


def test_palette():
    """Themes go under QuickCSS's colours and over ClientTheme's, also while QuickCSS is off."""
    fresh()
    asked_before = oncord_api.hooks["plugin_enabled"]
    if not asked_before(themes.LAYER):  # until core/oncord.py says so itself
        oncord_api.hooks["plugin_enabled"] = lambda name: name == themes.LAYER or asked_before(name)
    themes.start(lambda: ASKED.append(1), interval=0.05)
    assert palette() == {}
    put("a.css", "--text-normal: #111111; --text-muted: #222222; --background-primary: #333333;")
    put("b.css", "--text-normal: #444444;")
    assert wait_for(lambda: ASKED), "the page isn't told about new files"
    assert palette() == {}
    themes.set_on("b.css", True)
    themes.set_on("a.css", True)
    assert palette()["text-default"] == "111111ff"  # the last one switched on
    themes.set_on("a.css", False)
    assert palette() == {"text-default": "444444ff"}
    put("b.css", "--text-normal: #555555;")
    assert palette() == {"text-default": "555555ff"}
    themes.set_on("a.css", True)
    plugin("ClientTheme", True)
    assert palette()["chat-background"] == "333333ff" and "border-subtle" in palette()
    Q.CSS.write_text(":root { --text-normal: #666666; }", encoding="utf-8")
    plugin("QuickCSS", True)
    got = palette()
    assert got["text-default"] == "666666ff" and got["text-muted"] == "222222ff"
    plugin("QuickCSS", False)
    plugin("ClientTheme", False)
    remove(themes.folder() / "a.css")
    remove(themes.folder() / "b.css")
    assert palette() == {}
    done = len(ASKED)
    assert wait_for(lambda: len(ASKED) > done or themes._seen["stamp"] == [])
    time.sleep(0.2)
    done = len(ASKED)
    time.sleep(0.3)
    assert len(ASKED) == done, "nothing changed"
    oncord_api.palette_layers.pop(themes.LAYER)
    oncord_api.hooks["plugin_enabled"] = asked_before


if __name__ == "__main__":
    test_listing()
    test_names()
    test_bad_files()
    test_cache()
    test_palette()
    print("themes ok")
