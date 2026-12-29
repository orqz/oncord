# SPDX-License-Identifier: GPL-3.0-or-later
"""core/files.py and the settings file: writes are whole, none is lost, and an unreadable settings.json is never
overwritten."""

import json
import os
import pathlib
import threading

import parity_common  # noqa: F401  (loads oncord with a temp settings folder)

import files
import oncord
import settings_store


def test_write_atomic():
    path = oncord.CONFIG.parent / "sub" / "note.txt"
    files.write_atomic(path, "caf\u00e9\n")
    files.write_atomic(path, "two\n")
    assert path.read_bytes() == b"two\n"
    assert [p.name for p in path.parent.iterdir()] == ["note.txt"]
    assert os.name == "nt" or path.stat().st_mode & 0o777 == 0o600  # it may hold an API key


def test_settings_changes_at_once():
    oncord.CONFIG.write_text(json.dumps({"plugins": {}, "ui": {"kept": 1}}))
    names = [f"P{i}" for i in range(40)]
    threads = [threading.Thread(target=oncord.set_plugin, args=(n, True)) for n in names]
    [t.start() for t in threads]
    [t.join() for t in threads]
    data = json.loads(oncord.CONFIG.read_text(encoding="utf-8"))
    assert sorted(data["plugins"]) == sorted(names)
    assert data["ui"] == {"kept": 1}


def test_slow_reader_keeps_new_settings():
    """It read the file before the change."""
    oncord.CONFIG.write_text(json.dumps({"plugins": {"Old": True}}))
    read, go = threading.Event(), threading.Event()
    load = settings_store.load_settings

    def slow_load():
        data = load()
        if threading.current_thread().name == "slow":
            read.set()
            go.wait(1)
        return data

    settings_store.load_settings = slow_load
    try:
        slow = threading.Thread(target=oncord.settings, name="slow")
        slow.start()
        read.wait(5)
        oncord.CONFIG.write_text(json.dumps({"plugins": {"New": True}}))
        threading.Timer(0.2, go.set).start()
        assert oncord.settings()["plugins"] == {"New": True}
        slow.join()
        assert settings_store._cache["data"]["plugins"] == {"New": True}
    finally:
        settings_store.load_settings = load


def test_broken_settings_are_kept():
    oncord.CONFIG.write_text('{"plugins": {"Mine": true')
    settings_store._last["good"] = None  # as at a start
    oncord.set_plugin("Other", True)
    assert json.loads(oncord.CONFIG.read_text(encoding="utf-8"))["plugins"] == {"Other": True}
    assert "Mine" in oncord.CONFIG.with_name("settings.broken.json").read_text(encoding="utf-8")


def test_a_part_of_the_wrong_kind_is_kept():
    kept = oncord.CONFIG.with_name("settings.broken.json")
    kept.write_text("older")
    oncord.CONFIG.write_text('{"plugins": [], "config": {"A": {"b": 1}}}')  # nothing is lost with that one
    oncord.set_plugin("Other", True)
    assert kept.read_text(encoding="utf-8") == "older"
    was = '{"plugins": ["Mine"], "config": {"A": {"b": 1}}}'
    oncord.CONFIG.write_text(was)
    assert oncord.settings()["plugins"] == {} and oncord.CONFIG.read_text(encoding="utf-8") == was
    oncord.set_plugin("Other", True)
    now = json.loads(oncord.CONFIG.read_text(encoding="utf-8"))
    assert now == {"plugins": {"Other": True}, "config": {"A": {"b": 1}}}, now
    assert kept.read_text(encoding="utf-8") == was


def test_unreadable_settings_are_left_alone():
    oncord.CONFIG.write_text(json.dumps({"plugins": {"Mine": True}}))
    oncord.settings()

    def refuse(action, seconds=0):
        raise PermissionError(13, "in use")

    kept, oncord.retry = oncord.retry, refuse
    try:
        oncord.set_plugin("Other", True)
        raise AssertionError("saved over a file it couldn't read")
    except PermissionError:
        pass
    finally:
        oncord.retry = kept
    assert json.loads(oncord.CONFIG.read_text(encoding="utf-8"))["plugins"] == {"Mine": True}


def test_reads_name_their_encoding():
    """Without one Windows reads in its ANSI code page, so non-ASCII text breaks only there."""
    root = pathlib.Path(__file__).resolve().parents[1]
    bare = ".read_text" + "()"
    found = [
        str(f.relative_to(root))
        for top in ("core", "plugins", "tests", "tools", "windows", "macos")
        for f in sorted((root / top).rglob("*.py"))
        if bare in f.read_text(encoding="utf-8")
    ]
    assert not found, f"{bare} without an encoding in {', '.join(found)}"


if __name__ == "__main__":
    test_write_atomic()
    test_settings_changes_at_once()
    test_slow_reader_keeps_new_settings()
    test_broken_settings_are_kept()
    test_unreadable_settings_are_left_alone()
    test_reads_name_their_encoding()
    print("files ok")
