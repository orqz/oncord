# SPDX-License-Identifier: GPL-3.0-or-later
"""Plugins switched in settings.json while Discord runs: they are told, as if they were switched on the page."""

import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"  # no bridge thread, no live files
from helpers import wait_for

import oncord
import plugin_loader
import plugin_switch
import settings_store

WAIT = 0.05


def write(**plugins):
    settings_store.CONFIG.write_text(json.dumps({"plugins": plugins}), encoding="utf-8")
    settings_store.settings()  # the watching thread's look


def quiet(told):
    """What was told once nothing more can come."""
    time.sleep(WAIT * 6)
    out = told[:]
    told.clear()
    return out


def test_switch_in_file():
    settings_store.CONFIG = Path(tempfile.mkdtemp()) / "settings.json"
    plugin_switch.SETTLE = WAIT
    told = []
    for name in ("BlurNSFW", "PinDMs", "MessageLogger"):
        plugin_loader.find(name).on_switch = lambda on, name=name: told.append((name, on))
    write(BlurNSFW=True, PinDMs=False)
    plugin_switch.watch_file()
    assert quiet(told) == [], "nothing was switched yet"

    write(BlurNSFW=False, PinDMs=True)
    assert wait_for(lambda: len(told) == 2)
    assert sorted(quiet(told)) == [("BlurNSFW", False), ("PinDMs", True)]
    write(BlurNSFW=False, PinDMs=True, Unknown=True)
    assert quiet(told) == []

    # the page's switch tells them once, not twice
    oncord.set_plugin("BlurNSFW", True)
    assert told == [("BlurNSFW", True)]
    settings_store.settings()
    assert quiet(told) == [("BlurNSFW", True)]
    threads = [threading.Thread(target=settings_store.settings) for _ in range(20)]
    for t in threads:
        t.start()
    for i in range(10):
        oncord.set_plugin("BlurNSFW", i % 2 == 1)
        oncord.set_plugin("PinDMs", i % 2 == 0)
    for t in threads:
        t.join()
    assert len(quiet(told)) == 20

    # there and back before anyone looked
    now = {"BlurNSFW": True, "PinDMs": False}
    write(**{**now, "BlurNSFW": False})
    write(**now)
    assert quiet(told) == []

    # an editor that is half done, or a mistake in the file, switches nothing and stays as it is
    for text in ("", '{"plugins": {"BlurNSFW": tr'):
        settings_store.CONFIG.write_text(text, encoding="utf-8")
        settings_store.settings()
        assert quiet(told) == [] and settings_store.CONFIG.read_text(encoding="utf-8") == text
    write(**now)
    assert quiet(told) == []

    # one that stopped after errors gets another try, as with the page's switch
    plugin_loader._stopped = frozenset({"BlurNSFW"})
    write(BlurNSFW=False)
    assert quiet(told) == [("BlurNSFW", False)] and not plugin_loader.is_stopped("BlurNSFW")


if __name__ == "__main__":
    test_switch_in_file()
    print("switch in file ok")
