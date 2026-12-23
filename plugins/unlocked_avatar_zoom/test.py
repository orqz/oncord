# SPDX-License-Identifier: GPL-3.0-or-later
"""UnlockedAvatarZoom: the address table. Both limits have to go to 4x: the slider's range, and the zoom
the picture takes. With the first alone the bar goes on to 4x and the picture stops at 2x."""

import pathlib
import struct
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native

FOUR = struct.pack("<f", 4.0)
FMOV_S1 = {2.0: 0x1E201001, 4.0: 0x1E221001}  # arm64 `fmov s1, #x`
MOVK_X8 = {2.0: 0xF2E80008, 4.0: 0xF2E81008}  # arm64 `movk x8, #(x >> 16), lsl #48`


def fnv(data):
    h = 0xCBF29CE484222325
    for byte in data:
        h = (h ^ byte) * 0x100000001B3 & 0xFFFFFFFFFFFFFFFF
    return h


p = check_native.native_plugins()["unlocked_avatar_zoom"]
assert p["name"] == "UnlockedAvatarZoom" and set(p["os"]) == {"linux", "windows", "mac"}, p["os"].keys()
for osname, tables in p["os"].items():
    t = tables["2.0.101989"]
    assert set(t["fn"]) == {"UAZ_SLIDER", "UAZ_SET_ZOOM"}, (osname, t["fn"])
    assert len(t["patch"]) == 2, (osname, t["patch"])
    inside = {}
    for at, old, new in t["patch"]:
        for name, row in t["fn"].items():
            if row[0] <= at and at + len(old) <= row[0] + row[1]:
                inside[name] = (at, bytes(old), bytes(new))
    assert set(inside) == set(t["fn"]), f"{osname}: one patch in each function, {inside}"
    slider, zoom = inside["UAZ_SLIDER"], inside["UAZ_SET_ZOOM"]
    if osname == "mac":
        assert slider[1:] == tuple(struct.pack("<I", MOVK_X8[x]) for x in (2.0, 4.0)), slider
        assert zoom[1:] == tuple(struct.pack("<I", FMOV_S1[x]) for x in (2.0, 4.0)), zoom
        continue
    assert slider[1:] == (struct.pack("<f", 2.0), FOUR), slider
    # the load's offset counts from the end of the instruction, which is the end of the patch
    at, _, new = zoom
    four = t["data"]["UAZ_FOUR"]
    assert at + 4 + struct.unpack("<i", new)[0] == four[0], f"{osname}: the load must reach UAZ_FOUR"
    assert tuple(four[1:3]) == (4, fnv(FOUR)), f"{osname}: UAZ_FOUR is checked to be 4.0"
print("UnlockedAvatarZoom ok")
