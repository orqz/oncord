# SPDX-License-Identifier: GPL-3.0-or-later
"""A settings.json with a mistake in it: nothing goes off and nothing is lost."""

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"  # no bridge thread, no live files
import oncord
import plugin_loader
import plugin_switch
import settings_store

BROKEN = ('{"plugins": {"PinDMs": true, "Blur', "", "[]")
GOOD = {"plugins": {"PinDMs": True, "BlurNSFW": True}, "config": {"PinDMs": {"a": 1}}}
errors = []
settings_store.log.error = lambda text, *args: errors.append(text % args)


def write(what):
    settings_store.CONFIG.write_text(what if isinstance(what, str) else json.dumps(what), encoding="utf-8")


def on_disk():
    return settings_store.CONFIG.read_text(encoding="utf-8")


def copy():
    return settings_store.CONFIG.with_name("settings.broken.json")


def alone(test):
    """Plugins read the settings in the background: they wait, so they never see a file that is half written."""

    def run():
        with settings_store._read_lock:
            test()

    return run


def start(what):
    """A fresh folder, and oncord as at its start."""
    settings_store.CONFIG = Path(tempfile.mkdtemp()) / "settings.json"
    settings_store._last.update(good=None, told=None)
    settings_store._cache.update(stamp=settings_store._NEVER, data={"plugins": {}})
    write(what)
    errors.clear()
    return settings_store.settings()


@alone
def test_last_good_settings_stay():
    for text in BROKEN:
        good = start(GOOD)
        write(text)
        for _ in range(50):
            assert settings_store.settings() is good and settings_store.load_settings() == GOOD, text
        assert plugin_loader.is_on("PinDMs")
        assert len(errors) == 1 and "the last good settings" in errors[0], errors
        write(text + " ")
        settings_store.settings()
        settings_store.settings()
        assert len(errors) == 2, "another version of the file"
        assert on_disk() == text + " " and not copy().exists(), "reading changes nothing"
        now = {"plugins": {"PinDMs": True}}
        write(now)
        assert settings_store.settings() == now and len(errors) == 2


@alone
def test_a_change_while_it_is_broken():
    for text in BROKEN:
        start(GOOD)
        write(text)
        oncord.set_plugin("MessageLogger", True)
        want = {**GOOD, "plugins": {**GOOD["plugins"], "MessageLogger": True}}
        assert json.loads(on_disk()) == want and settings_store.settings() == want
        assert copy().read_text(encoding="utf-8") == text if text else not copy().exists()
        # that change counts as good too, before anyone read the file again
        write(text)
        settings_store.save_keys("PinDMs", {"b": 2})
        assert json.loads(on_disk()) == {**want, "config": {"PinDMs": {"a": 1, "b": 2}}}


@alone
def test_a_failed_change_leaves_the_file():
    start(GOOD)
    write(BROKEN[0])

    def fail(_path, _text):
        raise OSError(28, "disk full")

    real, settings_store.write_atomic = settings_store.write_atomic, fail
    try:
        oncord.set_plugin("MessageLogger", True)
        raise AssertionError("it said it was saved")
    except OSError:
        pass
    finally:
        settings_store.write_atomic = real
    assert on_disk() == BROKEN[0] and settings_store.settings() == GOOD


@alone
def test_a_start_with_a_broken_file():
    for text in BROKEN:
        assert start(text) == {"plugins": {}} and on_disk() == text and not copy().exists()
        assert len(errors) == 1 and "defaults" in errors[0], errors
        write(GOOD)
        assert settings_store.settings() == GOOD, "repaired while Discord runs"

        start(text)
        oncord.set_plugin("MessageLogger", True)
        assert json.loads(on_disk()) == {"plugins": {"MessageLogger": True}}
        assert copy().read_text(encoding="utf-8") == text if text else not copy().exists()


def test_the_user_is_told():
    shown = []
    plugin_switch.notices.DESKTOP_ALERTS = True
    plugin_switch.notices.later = lambda title, text: shown.append(("start", text))
    plugin_switch.notices.notify = lambda text: shown.append(("now", text))
    start(GOOD)
    assert plugin_switch.tell_broken() is None and shown == []
    write('{\n "plugins": {"PinDMs": true,}\n}')
    text = "There's a mistake in settings.json (line 2). oncord uses your last settings until it's fixed."
    assert plugin_switch.tell_broken() == text and shown == [("now", text)]
    start("[]")
    text = (
        "There's a mistake in settings.json. oncord started without your settings. "
        "Fix it before you switch anything on."
    )
    plugin_switch._known, shown[:] = None, []
    plugin_switch.watch_file()
    assert shown == [("start", text)]

    plugin_switch.BROKEN_SETTLE = 60  # the file is looked at again once an editor had time to finish
    for i in range(3):
        write("{" + " " * i)
        settings_store.settings()
        settings_store.settings()
    timer = plugin_switch._mistake["timer"]
    assert timer.is_alive() and len(shown) == 1
    timer.cancel()
    plugin_switch.notices.DESKTOP_ALERTS = False


if __name__ == "__main__":
    test_last_good_settings_stay()
    test_a_change_while_it_is_broken()
    test_a_failed_change_leaves_the_file()
    test_a_start_with_a_broken_file()
    test_the_user_is_told()
    print("broken settings ok")
