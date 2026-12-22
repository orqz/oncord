# SPDX-License-Identifier: GPL-3.0-or-later

import os
import pathlib
import sys
import tempfile

os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
import check_native  # noqa: E402
from helpers import message  # noqa: E402
from native_c import NATIVE  # noqa: E402

from parity_common import P, dispatch, turn_on  # noqa: E402

import oncord  # noqa: E402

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
    dispatch("MESSAGE_CREATE", message(mid, "200", "look", "7", "a", attachments=[{"id": "1"}]))
    assert oncord.plugin_command("HideMedia", f"https://discord.com/channels/100/200/{mid}") == "Media hidden."
assert FILE.read_text(encoding="utf-8").splitlines() == [f"@color\t{h.COLOR}", "300\tmedia hidden", "301\tmedia hidden"]
assert oncord.plugin_command("HideMedia", "https://discord.com/channels/100/200/300") == "Media shown."
assert FILE.read_text(encoding="utf-8").splitlines() == [f"@color\t{h.COLOR}", "301\tmedia hidden"]
oncord.plugin_command("HideMedia", "clear")
assert FILE.read_text(encoding="utf-8") == f"@color\t{h.COLOR}\n"
print("HideMedia ok")
