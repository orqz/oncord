# SPDX-License-Identifier: GPL-3.0-or-later
"""HideMedia's "media hidden" label: the table on every OS (the same rows as MessageLatency's) and the file
the Python half writes. Drawing it is chat_rows.h's cr_label, tested with MessageLatency."""

import os
import pathlib
import sys
import tempfile

os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
import check_native  # noqa: E402
from helpers import message  # noqa: E402
from native_c import NATIVE  # noqa: E402

from parity_common import P, dispatch, menu, turn_on  # noqa: E402

p = check_native.native_plugins()["hide_media"]
ml = check_native.native_plugins()["message_latency"]
assert p["name"] == "HideMedia" and set(p["os"]) == {"linux", "windows", "mac"}


def unprefixed(table):
    return {
        k: {n.split("_", 1)[1]: v for n, v in rows.items()} if isinstance(rows, dict) else rows
        for k, rows in table.items()
    }


for osname, tables in p["os"].items():
    assert unprefixed(tables["2.0.101989"]) == unprefixed(ml["os"][osname]["2.0.101989"]), (
        f"{osname}: the same rows as MessageLatency"
    )
src = (NATIVE.parent.parent / "plugins" / "hide_media" / "native.c").read_text(encoding="utf-8")
assert 'native_on("HideMedia")' in src and 'cr_table("native-hide-media.txt")' in src and "cr_hook_labels" in src

h = P["HideMedia"]
assert h.NATIVE is True and h.RESTART_NEEDED is False
FILE = pathlib.Path(os.environ["XDG_CONFIG_HOME"]) / "oncord" / "native-hide-media.txt"
turn_on("HideMedia")
dispatch("READY", {"user": {"id": "1"}})
assert FILE.read_text(encoding="utf-8") == f"@color\t{h.COLOR}\n"
for mid in ("300", "301"):
    dispatch("MESSAGE_CREATE", message(mid, "200", "look", "7", "a", attachments=[{"id": "1"}], guild_id="100"))
    assert menu("message", "HideMedia", "toggle", "200", mid) is None
assert FILE.read_text(encoding="utf-8").splitlines() == [f"@color\t{h.COLOR}", "300\tmedia hidden", "301\tmedia hidden"]
assert menu("message", "HideMedia", "toggle", "200", "300") is None
assert FILE.read_text(encoding="utf-8").splitlines() == [f"@color\t{h.COLOR}", "301\tmedia hidden"]
assert menu("message", "HideMedia", "toggle", "200", "301") is None
assert FILE.read_text(encoding="utf-8") == f"@color\t{h.COLOR}\n"
print("HideMedia ok")
