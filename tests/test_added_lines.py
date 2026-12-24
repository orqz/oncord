# SPDX-License-Identifier: GPL-3.0-or-later
"""The files that grow at their end (LineFile, ChatFile), menu answers asked once per event, and that old gateway
messages don't stay in memory. No network."""

import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"
import chat_rows
import gateway
import menus
from files import LineFile

folder = Path(tempfile.mkdtemp())


def read(path):
    """What the native side makes of a file: the last line of a key wins."""
    return dict(line.split("\t") for line in path.read_text(encoding="utf-8").splitlines())


# LineFile
path, f = folder / "a.txt", LineFile()
assert not f.add(path, ["1\tone\n"]) and not path.exists(), "never written: the whole file is needed first"
f.write(path, ["1\tone\n", "2\ttwo\n"])
inode = path.stat().st_ino
assert f.add(path, ["1\t\u00fcber\n"]) and f.add(path, ["3\tthree\n"])
assert path.stat().st_ino == inode and read(path) == {"1": "\u00fcber", "2": "two", "3": "three"}
times = set()
for _ in range(20):  # each has a time of its own, however fast they come
    assert f.add(path, ["3\tthree\n"])
    times.add(path.stat().st_mtime_ns)
assert len(times) > 1
path.write_text("someone else's\n", encoding="utf-8")
assert not f.add(path, ["4\tfour\n"]), "changed by another program"
f.write(path, ["1\tone\n"])
path.unlink()
assert not f.add(path, ["4\tfour\n"]) and not path.exists()
f.write(path, ["1\tone\n"])
assert not f.add(folder / "b.txt", ["4\tfour\n"]), "another file"
added = 0
while f.add(path, [f"{added}\tx\n"]):
    added += 1
assert added == f.LEAST, "then it is written whole again"

# ChatFile: the file always says what its lines do
rows = chat_rows.ChatFile("x")
rows.path = folder / "native-x.txt"


def check(whole):
    before = rows.path.stat().st_ino if rows.path.exists() else None
    rows.write()
    want = {f"@{k}": v for k, v in rows.options.items()} | dict(rows.lines)
    assert read(rows.path) == want, (read(rows.path), want)
    assert (rows.path.stat().st_ino != before) == whole


rows.option("color", "aabbcc")
rows.set("10", "a")
check(whole=True)
rows.set("11", "b")
rows.set("10", "c")
check(whole=False)
rows.set("11", None)  # gone: only a whole file can say so
check(whole=True)
rows.set("12", "d")
rows.option("color", "aabbcc")
check(whole=False)
rows.option("color", "ddeeff")
check(whole=True)
rows.set("13", "e")
rows.path.unlink()
check(whole=True)
rows.clear()
rows.set("14", "f")
check(whole=True)

# menu_update(): once per id for a whole event
asked, told = [], []
menus.api_hooks["menu_when_changed"] = lambda: told.append(1)
menus.message_menu("Test", "x", "X", lambda c, m: None, when=lambda i: asked.append(i) or True)
with menus.updates_together():
    menus.menu_update("message", "1", "2")
    with menus.updates_together():
        menus.menu_update("message", "1")
    assert not asked
assert asked == ["2", "1"] and len(told) == 1
menus.menu_update("message", "3")
assert asked[-1] == "3"
try:
    with menus.updates_together():
        menus.menu_update("message", "4")
        raise KeyError
except KeyError:
    pass
assert asked[-1] == "4"

# mitmproxy adds each gateway message to a list and never takes one out
flow = SimpleNamespace(metadata={}, websocket=SimpleNamespace(messages=[]))
for n in range(5):
    flow.websocket.messages.append(n)
    gateway.websocket_message(flow)
    assert flow.websocket.messages == [n]
print("added lines ok")
