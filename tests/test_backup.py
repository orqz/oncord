# SPDX-License-Identifier: GPL-3.0-or-later
"""Saving the settings to a file and loading them back. No window is opened."""

import base64
import json
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import remove, temp_home, temp_xdg

HOME = temp_home()
os.environ["USERPROFILE"] = str(HOME)
temp_xdg("CONFIG")
os.environ["ONCORD_DATA_DIR"] = str(temp_xdg("DATA"))
os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "core"))
import backup
import oncord  # noqa: F401
import paths
import plugin_loader
import settings_store
import themes
import updater

backup._today = lambda: "2026-01-02"
CSS = paths.config_dir() / "quickcss.css"
HOOK = "https://discord.com/api/webhooks/123/abc"
MINE = {
    "plugins": {"QuickCSS": True, "MyOwn": False},
    "config": {
        "GifProviderSwitcher": {"provider": "giphy", "tenorKey": "T-KEY", "giphyKey": "G-KEY"},
        "MusicRichPresence": {"apiKey": "L-KEY", "username": "sam"},
        "BetterSessions": {"known": ["HASH1"], "names": {"HASH1": "laptop"}, "checkInterval": 5},
        "RelationshipNotifier": {"known": {"42": "FRIEND"}, "groups": True},
        "MyOwn": {"where": [{"to": HOOK}], "bot_token": "B-KEY", "size": 3},
    },
    "ui": {"animated_logo": False},
    "themes": ["a.css"],
    "auto_update": False,
    "odd_key": 1,
}
SECRETS = ("T-KEY", "G-KEY", "L-KEY", "HASH1", "laptop", "FRIEND", "webhooks", "B-KEY")


def fresh():
    assert HOME in backup._downloads().parents or backup._downloads() == HOME
    for path in themes.folder().iterdir():
        remove(path)
    for path in list(paths.config_dir().glob("*.json")) + list(HOME.rglob("*.json")):
        remove(path)
    settings_store.CONFIG.write_text(json.dumps(MINE), encoding="utf-8")
    CSS.write_bytes(b":root { --text-normal: #fff; }\r\n/* \xe9 */")
    (themes.folder() / "a.css").write_text("--text-normal: red;", encoding="utf-8")


def everything():
    """Without native-*: plugins loaded here may write those at any moment."""
    files = [p for p in paths.config_dir().rglob("*") if not p.name.startswith("native-")]
    return {str(p): p.read_bytes() for p in files if p.is_file()}


def assert_same(before, about=""):
    now = everything()
    changed = sorted(Path(p).name for p in before.keys() | now.keys() if before.get(p) != now.get(p))
    assert not changed, (changed, about)


def bring(data):
    path = Path(tempfile.mkdtemp()) / "b.json"
    path.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
    return backup.import_settings(path)


def test_export():
    fresh()
    first = backup.export_settings()
    assert first == HOME / "oncord-backup-2026-01-02.json"  # no Downloads: home
    (HOME / "Downloads").mkdir(exist_ok=True)
    first = backup.export_settings()
    assert first == HOME / "Downloads" / "oncord-backup-2026-01-02.json"
    kept = first.read_bytes()
    assert backup.export_settings().name == "oncord-backup-2026-01-02 (2).json" and first.read_bytes() == kept
    data = json.loads(kept)
    assert set(data) == backup.KEYS and data["oncord_backup"] == 1 and data["version"] == updater.current_version()
    assert not [s for s in SECRETS if s.encode() in kept]
    assert data["settings"]["config"]["GifProviderSwitcher"] == {"provider": "giphy"}
    assert data["settings"]["config"]["MyOwn"] == {"size": 3} and "odd_key" not in data["settings"]
    assert data["themes"] == {"a.css": "--text-normal: red;"}
    settings_store.CONFIG.write_text("{broken", encoding="utf-8")
    try:
        backup.export_settings()
        raise AssertionError("a backup of a broken file")
    except OSError:
        pass


def test_moved_downloads():
    """The system's answer comes before ~/Downloads, unless that folder is gone."""
    (HOME / "Downloads").mkdir(exist_ok=True)
    moved = Path(tempfile.mkdtemp())
    real = backup._system_downloads, backup.paths
    backup.paths = SimpleNamespace(under_test=lambda: False)
    try:
        for answer, want in ((moved, moved), (moved / "gone", HOME / "Downloads"), (None, HOME / "Downloads")):
            backup._system_downloads = lambda: answer
            assert backup._downloads() == want
    finally:
        backup._system_downloads, backup.paths = real


def test_secret_rule():
    for name in ("bot_token", "openaiKey", "key", "authHeader", "sessionId", "webhookUrl", "password"):
        assert backup._looks_secret(name, "x"), name
    for name in ("hotkey", "keywords", "author", "username", "idsList"):
        assert not backup._looks_secret(name, "x"), name
    for value in (HOOK, "mfa." + "a" * 30, "https://me:pw@host/", "https://host/?api_key=1"):
        assert backup._looks_secret("where", [value]), value
    assert not backup._looks_secret("where", "https://host/?q=") and not backup._looks_secret("token", "")


def test_left_out():
    """The left-out list names real settings, and no other setting looks like a secret."""
    for plugin, key in backup.LEFT_OUT:
        module = plugin_loader.find(plugin)
        source = Path(module.__file__).read_text(encoding="utf-8") if module else None
        assert key == "names" or source and f'"{key}"' in source, (plugin, key)
    for p in plugin_loader.PLUGINS:
        for key, d in getattr(getattr(p, "SETTINGS", None), "defs", {}).items():
            assert (p.NAME, key) in backup.LEFT_OUT or not backup._SECRET_NAME.search(key), (p.NAME, key)
            assert not backup._looks_secret("x", d.get("default")), (p.NAME, key)
    assert backup.LEFT_OUT_TEXT.endswith(".") and "\n" not in backup.LEFT_OUT_TEXT


def test_import():
    fresh()
    file = backup.export_settings()
    css = CSS.read_bytes()
    now = {
        "plugins": {"NoTrack": True},
        "debug": True,
        "odd_key": 2,
        "themes": ["mine.css"],
        "config": {"GifProviderSwitcher": {"provider": "tenor", "tenorKey": "HERE"}, "NoTrack": {"x": 1}},
    }
    settings_store.CONFIG.write_text(json.dumps(now), encoding="utf-8")
    CSS.write_text("mine", encoding="utf-8")
    (themes.folder() / "a.css").write_text("changed", encoding="utf-8")
    (themes.folder() / "mine.css").write_text("mine", encoding="utf-8")
    ok, text = backup.import_settings(file)
    assert ok and text == "Restored. Restart Discord to apply everything.", text
    got = settings_store.read_settings()
    assert got["plugins"] == MINE["plugins"] and got["themes"] == ["a.css"] and got["ui"] == MINE["ui"]
    assert got["auto_update"] is False and "debug" not in got and got["odd_key"] == 2
    assert got["config"]["GifProviderSwitcher"] == {"provider": "giphy", "tenorKey": "HERE"}
    assert "NoTrack" not in got["config"]
    assert CSS.read_bytes() == css  # byte for byte
    assert (themes.folder() / "a.css").read_text(encoding="utf-8") == "--text-normal: red;"
    assert (themes.folder() / "mine.css").exists()
    assert not list(paths.config_dir().rglob("*.tmp"))
    # and back again, with the backup made on the way
    ok, text = backup.import_settings(paths.config_dir() / "before-import-2026-01-02.json")
    assert ok and (paths.config_dir() / "before-import-2026-01-02 (2).json").is_file(), text
    assert settings_store.read_settings() == now and CSS.read_text(encoding="utf-8") == "mine"
    # secrets someone put into the file aren't taken
    data = json.loads(file.read_bytes())
    data["settings"]["config"]["GifProviderSwitcher"]["tenorKey"] = "THEIRS"
    assert bring(data)[0] and settings_store.read_settings()["config"]["GifProviderSwitcher"]["tenorKey"] == "HERE"
    # a broken settings.json is kept aside
    settings_store.CONFIG.write_text("{broken", encoding="utf-8")
    assert backup.import_settings(file)[0] and settings_store.read_settings()["plugins"] == MINE["plugins"]
    assert (paths.config_dir() / "settings.broken.json").read_text(encoding="utf-8") == "{broken"


def test_bad_files_change_nothing():
    fresh()
    good = json.loads(backup.export_settings().read_bytes())
    before = everything()

    def changed(**new):
        return dict(good, **new)

    def settings(**new):
        return changed(settings=dict(good["settings"], **new))

    bad = [
        b"",
        b"\xff\xfe\x00",
        b"[]",
        b"{}",
        b"null",
        b"[" * 200000,
        b'{"oncord_backup": 1}',
        json.dumps(good).encode()[:-20],
        json.dumps(good).replace('"size": 3', '"size": NaN').encode(),
        json.dumps(good).replace('"size": 3', '"size": 1e999').encode(),
        json.dumps(good).replace('"size": 3', '"size": ' + "[" * 60 + "]" * 60).encode(),
        json.dumps(good).replace('"size": 3', '"size": ' + "9" * 5000).encode(),
        changed(oncord_backup="1"),
        changed(oncord_backup=True),
        changed(oncord_backup=0),
        changed(extra=1),
        changed(version=1),
        changed(settings=[]),
        changed(quickcss=3),
        changed(themes=[]),
        changed(quickcss="\ud800"),
        changed(themes={"a.css": 1}),
        changed(themes={"a.css": "", "A.css": ""}),
        settings(plugins={"X": 1}),
        settings(plugins=[]),
        settings(config={"X": 1}),
        settings(themes=["../a.css"]),
        settings(themes="a.css"),
        settings(debug="yes"),
        settings(other=1),
        settings(config={"X": {"y": "\ud800"}}),
    ]
    bad += [
        changed(themes={name: "x"}) for name in ("../x.css", "..\\x.css", "C:\\x.css", "/x.css", "x.exe", "nul.css", "")
    ]
    for data in bad:
        ok, text = bring(data)
        assert not ok and text.endswith(".") and len(text) < 80, (str(data)[:80], text)
        assert_same(before, str(data)[:80])
    ok, text = bring(changed(oncord_backup=2, new_part={}))
    assert not ok and "newer" in text
    assert not backup.import_settings(HOME / "missing.json")[0] and not backup.import_settings(HOME)[0]
    most, backup.MAX_BYTES = backup.MAX_BYTES, 100
    assert "too big" in bring(good)[1]
    backup.MAX_BYTES = most
    assert_same(before)


def test_failed_write_is_undone():
    fresh()
    good = json.loads(backup.export_settings().read_bytes())
    good.update(quickcss="new", themes={"a.css": "new", "new.css": "new"})
    before = everything()
    edit = settings_store.edit_settings

    def fail(change):
        raise OSError("disk full")

    settings_store.edit_settings = fail
    try:
        ok, text = bring(good)
    finally:
        settings_store.edit_settings = edit
    assert not ok and "still there" in text
    after = everything()
    assert {k: v for k, v in after.items() if "before-import" not in k} == before


def test_pick_file():
    """With a made-up subprocess: no window."""
    runs, answer = [], {}

    def run(cmd, **more):
        runs.append((cmd, more))
        if "error" in answer:
            raise answer["error"]
        return SimpleNamespace(returncode=answer.get("code", 0), stdout=answer.get("out", b""))

    fake_sys = SimpleNamespace(platform="win32")
    tools = {"powershell": "ps", "zenity": "z", "kdialog": "k"}
    real = backup.subprocess, backup.sys, backup.shutil
    backup.subprocess = SimpleNamespace(
        run=run, DEVNULL=-3, PIPE=-1, TimeoutExpired=subprocess.TimeoutExpired, CREATE_NO_WINDOW=0x08000000
    )
    backup.sys = fake_sys
    backup.shutil = SimpleNamespace(which=tools.get)
    try:
        name = "C:/\u03b1 b/x.JSON"
        answer["out"] = base64.b64encode(name.encode())
        assert backup.pick_file() == Path(name)
        cmd, more = runs[-1]
        assert cmd[0] == "ps" and more["creationflags"] == 0x08000000 and more["timeout"] == backup.PICK_TIMEOUT
        answer["out"] = b""
        assert backup.pick_file() is None  # cancelled
        for fake_sys.platform, program in (("darwin", "osascript"), ("linux", "zenity")):
            answer.update(out="/home/\u03b1/x.json\n".encode(), code=0)
            assert backup.pick_file() == Path("/home/\u03b1/x.json") and runs[-1][0][0] == program
            answer["code"] = 1
            assert backup.pick_file() is None
        answer.update(code=0, out=b"/home/x.txt\n")
        assert backup.pick_file() is None
        del tools["zenity"]
        answer["out"] = b"/home/x.json\n"
        assert backup.pick_file() == Path("/home/x.json") and runs[-1][0][0] == "kdialog"
        for answer["error"] in (subprocess.TimeoutExpired("k", 1), FileNotFoundError()):
            assert backup.pick_file() is None
        del tools["kdialog"]
        count = len(runs)
        assert backup.pick_file() is None and len(runs) == count
        with backup._picking:  # one is open already
            got = []
            t = threading.Thread(target=lambda: got.append(backup.pick_file()))
            t.start()
            t.join(5)
            assert got == [None]
    finally:
        backup.subprocess, backup.sys, backup.shutil = real


if __name__ == "__main__":
    test_export()
    test_moved_downloads()
    test_secret_rule()
    test_left_out()
    test_import()
    test_bad_files_change_nothing()
    test_failed_write_is_undone()
    test_pick_file()
    print("backup ok")
