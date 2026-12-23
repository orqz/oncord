# SPDX-License-Identifier: GPL-3.0-or-later
"""NoUnblockToJump: the address table on every OS (two patches, each turning a check's answer into "no"),
and the switch."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
import check_native  # noqa: E402
from native_c import NATIVE  # noqa: E402

from parity_common import P  # noqa: E402


def test_tables():
    p = check_native.native_plugins()["no_unblock_to_jump"]
    assert p["name"] == "NoUnblockToJump" and set(p["os"]) == {"linux", "windows", "mac"}
    for osname, tables in p["os"].items():
        t = tables["2.0.101989"]
        assert set(t["fn"]) == {"NU_VERDICT"} and not t["start"], osname
        a, n, _h = t["fn"]["NU_VERDICT"]
        assert n > 0x300, osname
        assert len(t["patch"]) == 2, osname
        for at, frm, to in t["patch"]:
            assert a <= at and at + len(frm) <= a + n, (osname, hex(at))
            if osname == "mac":
                old, new = int.from_bytes(frm, "little"), int.from_bytes(to, "little")
                # tbz w0, #0, +off  ->  b +off (same offset)
                assert old & 0xFFF8001F == 0x36000000 and new >> 26 == 0b000101, hex(new)
                assert (old >> 5) & 0x3FFF == new & 0x3FFFFFF
            else:
                assert frm == bytes((0x84, 0xC0)) and to == bytes((0x31, 0xC0))


def test_switch():
    src = (NATIVE.parent.parent / "plugins" / "no_unblock_to_jump" / "native.c").read_text(encoding="utf-8")
    assert 'native_on("NoUnblockToJump")' in src and "native_patch_all(b)" in src
    nu = P["NoUnblockToJump"]
    assert nu.NATIVE is True and nu.RESTART_NEEDED is True and nu.DESCRIPTION


if __name__ == "__main__":
    test_tables()
    test_switch()
    print("NoUnblockToJump native ok")
