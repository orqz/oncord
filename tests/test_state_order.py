# SPDX-License-Identifier: GPL-3.0-or-later
"""Two threads write native-state.txt at once (a click, the updater's result): the newer state stays."""

import tempfile
import threading
from pathlib import Path

import parity_common  # noqa: F401  (loads oncord with temp folders)

import oncord_native as n


def test_newer_state_stays():
    """The click's thread reads "looking", then waits; the updater's thread writes its result meanwhile."""
    n.STATE = Path(tempfile.mkdtemp()) / "native-state.txt"
    for name in ("plugins", "options", "plugin_info", "plugin_settings", "menu_entries"):
        n.hooks[name] = list
    said, read, go = ["looking"], threading.Event(), threading.Event()

    def about():
        now = list(said)
        if threading.current_thread() is slow:
            read.set()
            go.wait(5)
        return now

    n.hooks["about"] = about
    slow = threading.Thread(target=n.write_state)
    slow.start()
    assert read.wait(5)
    said[0] = "can't reach GitHub"
    n.write_state()
    go.set()
    slow.join(5)
    assert n.STATE.read_text(encoding="utf-8") == "#can't reach GitHub\n", n.STATE.read_text(encoding="utf-8")
    said[0] = "up to date"
    n.write_state()
    assert "up to date" in n.STATE.read_text(encoding="utf-8")


if __name__ == "__main__":
    test_newer_state_stays()
    print("state order ok")
