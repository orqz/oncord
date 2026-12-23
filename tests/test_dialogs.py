# SPDX-License-Identifier: GPL-3.0-or-later
"""core/dialogs.py and core/profile_lines.py: the files that preload/native/dialog.h and profile.h draw from,
and that both sides agree on their limits. No network."""

import re
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import parity_common  # noqa: F401  (a config folder of its own)

import dialogs
import oncord_native
import paths
import profile_lines

NATIVE = ROOT / "preload" / "native"
dialog_h, profile_h = ((NATIVE / f"{n}.h").read_text(encoding="utf-8") for n in ("dialog", "profile"))


def number(text, name):
    return int(re.search(rf"^#define {name} (\d+)", text, re.M).group(1))


# a dialog
file = paths.config_dir() / dialogs.FILE
running = []
oncord_native.plugin_active = lambda name: name in running
assert dialogs.show("P", "Title") is False and not file.exists(), "no Phoenix draws it: the plugin answers itself"
running.append("dialog")
many = [(f"l{i}", i) for i in range(99)]
assert dialogs.show("P", "A\tb\nc", "sub", icon="i", picture="p", height=40, fields=many, buttons=[("Go", "go 1")] * 9)
lines = [line.split("\t") for line in file.read_text(encoding="utf-8").splitlines()]
assert lines[0][0] == "dialog" and lines[0][1].isdigit() and lines[0][2] == "P"
assert lines[1:4] == [["title", "A b c", "sub"], ["icon", "i"], ["picture", "p", "40"]], lines[:4]
kinds = [line[0] for line in lines]
assert kinds.count("field") == dialogs.MAX_FIELDS == number(dialog_h, "DL_MAX_FIELDS")
assert kinds.count("button") == dialogs.MAX_BUTTONS == number(dialog_h, "DL_MAX_BUTTONS")
first = lines[0][1]
dialogs.show("P", "again")
assert file.read_text(encoding="utf-8").split("\t")[1] != first, "each opening has its own number"
assert "\nonce\t" not in file.read_text(encoding="utf-8")
dialogs.show("P", "Sure?", buttons=[("Yes", "yes"), ("No", "")], once=True)
assert "\nonce\t1\n" in file.read_text(encoding="utf-8") and '"once"' in dialog_h
assert file.name in dialog_h
# as many plugins as call dl_add() and pf_add()
uses = {"dl_add(": 0, "pf_add(": 0}
for path in (ROOT / "plugins").glob("*/native.c"):
    code = path.read_text(encoding="utf-8")
    for call in uses:
        uses[call] += call in code
assert uses["dl_add("] <= number(dialog_h, "DL_MAX_PLUGINS") and uses["pf_add("] <= number(profile_h, "PF_MAX"), uses


# an opened profile
def req(path, method="GET"):
    return types.SimpleNamespace(oncord_path=path.split("?")[0], path="/api/v9" + path, method=method)


assert profile_lines.opened(req("/users/7/profile?guild_id=5&type=popout"), {}) == ("7", "5")
assert profile_lines.opened(req("/users/7/profile"), {}) == ("7", None)
assert profile_lines.opened(req("/users/7/profile", "PATCH"), {}) is None
assert profile_lines.opened(req("/users/@me/profile"), {}) is None
assert profile_lines.opened(req("/users/7/profile"), None) is None

s = profile_lines.Sections("test")
one = profile_lines.item("a\tb", "pic", "go\n1", "two", 0x00FF10)
assert one == "a b\x1fpic\x1fgo 1\x1ftwo\x1f00ff10", one
s.set("7", "5", profile_lines.ROWS, "Things", [one], first=3)
assert s.path.name == "native-profile-test.txt"
assert s.path.read_text(encoding="utf-8") == f"7\t5\tr\t3\tThings\t{one}\n"
before = s.path.stat().st_mtime_ns
s.set("7", "5", profile_lines.ROWS, "Things", [one], first=3)
assert s.path.stat().st_mtime_ns == before, "nothing new: not written again"
s.set("7", "5", profile_lines.ROWS, "Things", [])
assert s.path.read_text(encoding="utf-8") == ""
for i in range(profile_lines.KEEP + 5):
    s.set(i, None, profile_lines.LABELS, "L", [one])
assert len(s.people()) == profile_lines.KEEP and ("0", "0") not in s.people()
s.clear()
assert not s.people()
print("dialogs and profile sections ok")
