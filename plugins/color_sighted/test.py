# SPDX-License-Identifier: GPL-3.0-or-later
"""ColorSighted: every function that shapes a status mark is patched on every OS, and each patch zeroes the status."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
import check_native

ZEROED = {  # what may be written: a register set to 0, or a test of 0
    "linux": {"31c06690", "31c090", "31ed"},
    "windows": {"31c090", "31db90", "4531c0"},
    "mac": {"e8031f2a", "ff1f0072", "f4031faa"},
}

p = check_native.native_plugins()["color_sighted"]
assert p["name"] == "ColorSighted" and set(p["os"]) == set(ZEROED)
for osname, tables in p["os"].items():
    t = tables["2.0.101989"]
    assert set(t["fn"]) == {"CS_MARK", "CS_GEOMETRY", "CS_AVATAR"}, osname
    hit = set()
    for at, frm, to in t["patch"]:
        owner = [n for n, (a, ln, _h) in t["fn"].items() if a <= at and at + len(frm) <= a + ln]
        assert len(owner) == 1 and len(frm) == len(to) and frm != to, (osname, hex(at))
        assert to.hex() in ZEROED[osname], (osname, to.hex())
        hit |= set(owner)
    assert hit == set(t["fn"]), (osname, hit)
print("ColorSighted native ok")
