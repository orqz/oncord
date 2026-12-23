# SPDX-License-Identifier: GPL-3.0-or-later
"""SYSTEMS in plugin.py says where a plugin can work. Elsewhere it is missing from the page and the counts,
and a saved "on" for it stays. The docs' "Linux only" comes from it too."""

import json
import os
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"
_home = tempfile.mkdtemp()
for _name in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME"):
    os.environ[_name] = _home
sys.path.insert(0, str(ROOT / "core"))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
import check_native
import gen_docs

import connections_page
import oncord
import oncord_native
import plugin_info
import plugin_loader


def test_works_here():
    p = types.SimpleNamespace(SYSTEMS=("linux",))
    assert plugin_info.works_here(p, "linux") and not plugin_info.works_here(p, "windows")
    assert all(plugin_info.works_here(types.SimpleNamespace(), s) for s in plugin_info.SYSTEM_NAMES)
    assert plugin_info.THIS_SYSTEM in plugin_info.SYSTEM_NAMES


def test_every_plugin_names_real_systems():
    """Known names only, and a native plugin names no system it isn't ported to."""
    natives = {p["name"]: p for p in check_native.native_plugins().values()}
    for path in sorted((ROOT / "plugins").glob("*/plugin.py")):
        info = gen_docs.plugin_info(path)
        if "SYSTEMS" not in info:
            continue
        systems = info["SYSTEMS"]
        assert isinstance(systems, tuple) and systems and set(systems) <= set(plugin_info.SYSTEM_NAMES), path
        if info.get("NAME") in natives:
            ported = {o for o, t in natives[info["NAME"]]["os"].items() if t}
            assert set(systems) <= ported, (path, systems, ported)
    assert gen_docs.plugin_info(ROOT / "plugins/no_middle_click_paste/plugin.py")["SYSTEMS"] == ("linux",)


def test_left_out_elsewhere():
    """NoMiddleClickPaste on Windows: not on the page or in the counts; its saved "on" stays."""
    oncord.CONFIG = Path(tempfile.mkdtemp()) / "settings.json"
    oncord.CONFIG.write_text(json.dumps({"plugins": {"NoMiddleClickPaste": True}}), encoding="utf-8")
    kept = plugin_info.THIS_SYSTEM, list(plugin_loader.PLUGINS)
    infos = [gen_docs.plugin_info(p) for p in (ROOT / "plugins").glob("*/plugin.py")]
    try:
        for system, shown in (("linux", True), ("windows", False), ("mac", False)):
            plugin_info.THIS_SYSTEM = system
            plugin_loader.PLUGINS[:] = plugin_loader.load_plugins()
            names = {p.NAME for p in plugin_loader.PLUGINS}
            assert ("NoMiddleClickPaste" in names) is shown, system
            page = {row[0] for row in oncord_native.hooks["plugins"]()}
            cards = {row[0] for row in connections_page.hooks["plugins"]()}
            info = {row[0] for row in oncord_native.hooks["plugin_info"]()}
            assert ("NoMiddleClickPaste" in page) is shown and page == cards == info == names, system
            assert names == {i["NAME"] for i in infos if system in i.get("SYSTEMS", (system,))}
        assert json.loads(oncord.CONFIG.read_text(encoding="utf-8"))["plugins"] == {"NoMiddleClickPaste": True}
    finally:
        plugin_info.THIS_SYSTEM = kept[0]
        plugin_loader.PLUGINS[:] = kept[1]


def test_saved_on_stays():
    """Also for a plugin that isn't loaded here."""
    root = Path(tempfile.mkdtemp())
    elsewhere = next(s for s in plugin_info.SYSTEM_NAMES if s != plugin_info.THIS_SYSTEM)
    for name, extra in (("ready", ""), ("later", f'SYSTEMS = ("{elsewhere}",)\n')):
        (root / "plugins" / name).mkdir(parents=True)
        (root / "plugins" / name / "plugin.py").write_text(f'NAME = "{name}"\n{extra}', encoding="utf-8")
    saved = {"plugins": {"later": True}, "oncord_chat": True}  # and an option older versions had
    oncord.CONFIG = Path(tempfile.mkdtemp()) / "settings.json"
    oncord.CONFIG.write_text(json.dumps(saved), encoding="utf-8")
    kept = plugin_loader.ROOT, list(plugin_loader.PLUGINS)
    try:
        plugin_loader.ROOT = root
        plugin_loader.PLUGINS[:] = plugin_loader.load_plugins()
        assert [row[0] for row in oncord_native.hooks["plugins"]()] == ["ready"] and not plugin_loader.is_on("later")
        assert "oncord_chat" not in {row[0] for row in oncord_native.hooks["options"]()}
        oncord_native.hooks["set_plugin"]("ready", True)
        assert json.loads(oncord.CONFIG.read_text(encoding="utf-8")) == {
            **saved,
            "plugins": {"later": True, "ready": True},
        }
    finally:
        plugin_loader.ROOT = kept[0]
        plugin_loader.PLUGINS[:] = kept[1]


def test_docs_follow_it():
    folder = Path(tempfile.mkdtemp()) / "plugins" / "x"
    folder.mkdir(parents=True)
    path = folder / "plugin.py"
    path.write_text('NAME = "X"\nDESCRIPTION = "Does x"\nSYSTEMS = ("windows", "mac")\n', encoding="utf-8")
    assert gen_docs.plugin_info(path)["WHERE"] == ["Windows", "macOS"]
    path.write_text('NAME = "X"\nDESCRIPTION = "Does x"\n', encoding="utf-8")
    assert gen_docs.plugin_info(path)["WHERE"] == list(gen_docs.SYSTEMS.values())
    assert "NoMiddleClickPaste (Linux only)" in gen_docs.counts()["some"]
    row = next(r for r in gen_docs.table("Chat").splitlines() if "**NoMiddleClickPaste**" in r)
    assert row.endswith("| native, Linux only |"), row


if __name__ == "__main__":
    test_works_here()
    test_every_plugin_names_real_systems()
    test_left_out_elsewhere()
    test_saved_on_stays()
    test_docs_follow_it()
    print("plugin systems ok")
