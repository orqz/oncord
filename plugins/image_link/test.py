# SPDX-License-Identifier: GPL-3.0-or-later
"""ImageLink: the message reaches Phoenix as Discord sent it, and the patch on every OS makes a check that
sometimes jumps away always do it."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
import check_native  # noqa: E402

from parity_common import P, dispatch, turn_on  # noqa: E402

URL = "https://i.imgur.com/cat.png"


def test_message_stays():
    turn_on("ImageLink")
    msg = {
        "id": "1",
        "channel_id": "2",
        "author": {"id": "3", "username": "a"},
        "content": URL,
        "embeds": [{"type": "image", "url": URL}],
    }
    assert dispatch("MESSAGE_CREATE", dict(msg)) == msg


def test_tables():
    p = check_native.native_plugins()["image_link"]
    assert p["name"] == "ImageLink" and set(p["os"]) == {"linux", "windows", "mac"}
    for osname, tables in p["os"].items():
        t = tables["2.0.101989"]
        a, n, _h = t["fn"]["IL_ONLY_LINK"]
        ((at, frm, to),) = t["patch"]
        assert a < at < a + n, osname
        if osname == "mac":
            old, new = int.from_bytes(frm, "little"), int.from_bytes(to, "little")
            assert old & 0xFF00001F == 0x54000001 and new >> 26 == 0b000101  # b.ne -> b
            assert (old >> 5) & 0x7FFFF == new & 0x3FFFFFF, "to the same place"
        else:
            assert frm == b"\x0f\x85" and to == b"\x90\xe9", osname  # the 4 bytes after say where, for both


def test_switch():
    il = P["ImageLink"]
    assert il.NATIVE and il.RESTART_NEEDED and il.DESCRIPTION


if __name__ == "__main__":
    test_message_stays()
    test_tables()
    test_switch()
    print("ImageLink ok")
