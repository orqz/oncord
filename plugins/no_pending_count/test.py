# SPDX-License-Identifier: GPL-3.0-or-later
"""NoPendingCount: the address table on every OS (each patch lies inside a checked function and zeroes a
register), and the switch."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
import check_native  # noqa: E402
from native_c import NATIVE  # noqa: E402

from parity_common import P  # noqa: E402

FNS = {"NP_DM_ROW", "NP_HOME_BADGE", "NP_HOME_COUNT", "NP_TITLE", "NP_APP_BADGE"}
p = check_native.native_plugins()["no_pending_count"]
assert p["name"] == "NoPendingCount" and set(p["os"]) == {"linux", "windows", "mac"}
for osname, tables in p["os"].items():
    t = tables["2.0.101989"]
    assert set(t["fn"]) == FNS and not t["start"], osname
    assert len(t["patch"]) == (5 if osname == "mac" else 6), osname
    hit = set()
    for at, frm, to in t["patch"]:
        owner = [n for n, (a, ln, _h) in t["fn"].items() if a <= at and at + len(frm) <= a + ln]
        assert len(owner) == 1 and len(frm) == len(to) and frm != to, (osname, hex(at))
        hit |= set(owner)
        if osname == "mac":
            word = int.from_bytes(to, "little")
            # mov xN, xzr, or str xzr, [xN, #imm]
            assert (word & 0xFFFFFFE0) == 0xAA1F03E0 or (word & 0xFFC0001F) == 0xF900001F, hex(word)
        else:
            assert to[0] in (0x31, 0x45), (osname, hex(at))  # xor reg, reg first
    assert hit == FNS, (osname, FNS - hit)

src = (NATIVE.parent.parent / "plugins" / "no_pending_count" / "native.c").read_text(encoding="utf-8")
assert 'native_on("NoPendingCount")' in src and "native_patch_all(b)" in src
np = P["NoPendingCount"]
assert np.NATIVE is True and np.RESTART_NEEDED is True and np.DESCRIPTION
print("NoPendingCount native ok")
