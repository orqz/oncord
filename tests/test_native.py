# SPDX-License-Identifier: GPL-3.0-or-later
"""The bridge between the proxy and the native oncord page (core/oncord_native.py)."""

import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
import oncord_native as n

d = Path(tempfile.mkdtemp())
n.DIR, n.STATE, n.REQUESTS, n.ACTIVE = d, d / "native-state.txt", d / "native-requests.txt", d / "native-active"
state = {"ClearURLs": False, "SilentTyping": True}
n.hooks.update(
    plugins=lambda: [(k, "does\tthings\nwell", v) for k, v in state.items()],
    set_plugin=lambda name, on: state.__setitem__(name, on),
)

n.write_state()
assert n.STATE.read_text(encoding="utf-8") == "ClearURLs\t0\tdoes things well\nSilentTyping\t1\tdoes things well\n", (
    n.STATE.read_text(encoding="utf-8")
)

n.REQUESTS.write_text("ClearURLs\t1\nNoSuchPlugin\t1\nSilentTyping\tmaybe\n")
assert n.apply_requests() is True
assert state == {"ClearURLs": True, "SilentTyping": True}, state
assert not n.REQUESTS.exists() and not n.REQUESTS.with_suffix(".work").exists()
assert n.apply_requests() is False

assert n.active() is False
n.ACTIVE.write_text(f"{os.getpid()}\n")
assert n.active() is True
n.ACTIVE.write_text("999999999\n")
assert n.active() is False
opts = {"debug": False}
n.hooks.update(
    options=lambda: [("debug", "Debug logging", "logs\tmore", opts["debug"])],
    set_option=lambda key, on: opts.__setitem__(key, on),
)
n.write_state()
assert n.STATE.read_text(encoding="utf-8").endswith("@debug\t0\tDebug logging\tlogs more\n"), n.STATE.read_text(
    encoding="utf-8"
)
n.REQUESTS.write_text("@debug\t1\n@nosuch\t1\n")
assert n.apply_requests() is True and opts == {"debug": True}, opts

acts = []
n.hooks.update(action=acts.append)
n.REQUESTS.write_text("*open_logs\n*check_updates\n")
assert n.apply_requests() is True and acts == ["open_logs", "check_updates"], acts
n.hooks.update(
    plugin_info=lambda: [("ClearURLs", "Clear URLs", "", False), ("MemberCount", "Member Count", "Chat", True)]
)
n.write_state()
lines = n.STATE.read_text(encoding="utf-8").splitlines()
assert "%ClearURLs\t*\tplugin\tClear URLs\t\t0" in lines, lines
assert "%MemberCount\t*\tplugin\tMember Count\tChat\t1" in lines, lines

# If a Phoenix is reading it, a little later
n.NOTICES, n.NOTICES_ACTIVE = d / "native-notices.txt", d / "native-notices-active"
n.NOTICES.write_text("old\tweeks ago\n" * 50, encoding="utf-8")
n.NOTICES_ACTIVE.write_text(f"{os.getpid()}\n")
n.NOTICE_KEPT = 0.3
size = n.NOTICES.stat().st_size
n.trim_notices()
assert "weeks" in n.NOTICES.read_text(encoding="utf-8"), "a Phoenix may not have read it yet"


def wait_blank(size):
    end = time.monotonic() + 8
    while n.NOTICES.read_bytes().strip() and time.monotonic() < end:
        time.sleep(0.05)
    assert n.NOTICES.read_bytes() == b"\n" * size, "the text is gone, and Phoenix's place in the file still right"


wait_blank(size)
assert n.notice("KeywordNotify", "Bea wrote: s\u00e9cret plans")
text = "KeywordNotify\tBea wrote: s\u00e9cret plans\n"
assert n.NOTICES.read_text(encoding="utf-8").endswith(text)
wait_blank(size + len(text.encode()))
n.NOTICES.write_bytes(b"new\tone that is longer than the old\n")
n._blank(0, b"old\tone\n")
assert n.NOTICES.read_bytes().startswith(b"new\tone")
n.NOTICES_ACTIVE.write_text("0\n")
n.trim_notices()
assert n.NOTICES.read_text(encoding="utf-8") == ""
# for the launchers: native-ready (this pid) only once native-state.txt is written
n.READY = d / "native-ready"
written, write = [], n.write_atomic
n.write_atomic = lambda path, text: (written.append(path), write(path, text))
n.start(lambda: 0)
assert n.READY.read_text(encoding="utf-8") == f"{os.getpid()}\n"
assert n.STATE in written[: written.index(n.READY)], written
print("native bridge ok")
