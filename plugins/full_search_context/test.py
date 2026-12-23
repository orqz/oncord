# SPDX-License-Identifier: GPL-3.0-or-later
"""FullSearchContext's table on every OS (the item helpers must be MessageMenuAPI's), and with the Phoenix
binaries at hand that the hooked function is the search result menu. Seeing the entries needs a logged-in
live test."""

import os
import pathlib
import re
import struct
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native
from native_c import NATIVE

p = check_native.native_plugins()["full_search_context"]
mm = check_native.native_plugins()["message_menu_api"]
assert p["name"] == "FullSearchContext" and set(p["os"]) == {"linux", "windows", "mac"} == set(mm["os"])
for osname, tables in p["os"].items():
    t = tables["2.0.101989"]
    assert set(t["fn"]) == {"FSC_BUILD", "FSC_PROPS", "FSC_WITH_ID", "FSC_WITH_ICON", "FSC_GROW", "FSC_CORE"}, osname
    assert set(t["start"]) == {"FSC_BUILD"} and not t["data"] and not t["patch"], osname
    m = mm["os"][osname]["2.0.101989"]["fn"]
    for k in ("PROPS", "WITH_ID", "WITH_ICON", "GROW", "CORE"):  # the same helpers as the chat menu's
        assert t["fn"]["FSC_" + k] == m["MM_" + k], (osname, k)
    assert t["fn"]["FSC_BUILD"][0] != m["MM_BUILD"][0]

src = (NATIVE.parent.parent / "plugins" / "full_search_context" / "native.c").read_text(encoding="utf-8")
py = (ROOT / "plugins" / "full_search_context" / "plugin.py").read_text(encoding="utf-8")
assert "RESTART_NEEDED = False" in py
assert "me_add_menu_items((struct me_vec *)out, &fsc_fns, ME_MESSAGE, FSC_NAME" in src
off = {k: int(v, 16) for k, v in re.findall(r"#define FSC_IN_(CHANNEL|MESSAGE) (0x[0-9a-f]+)", src)}
assert off == {"CHANNEL": 0x1F0, "MESSAGE": 0x1E8}

work = pathlib.Path(os.environ.get("ONCORD_PHX_DIR", pathlib.Path.home() / "Downloads/oncord-work-unzip/oncord-work"))
bins = {
    "linux": work / "dl-phx-linux/discord-phoenix",
    "windows": work / "dl-phx-win/Discord.exe",
    "mac": work / "dl-phx-mac/Discord",
}
checked = []
for osname, path in bins.items():
    if not path.exists():
        continue
    fh = open(path, "rb")
    mem = check_native.mmap.mmap(fh.fileno(), 0, access=check_native.mmap.ACCESS_READ)
    loads = {"linux": check_native.elf_loads, "windows": check_native.pe_loads, "mac": check_native.macho_loads}[
        osname
    ](mem)

    def read(va, n, loads=loads, mem=mem):
        for v, o, sz in loads:
            if v <= va and va + n <= v + sz:
                return mem[o + va - v : o + va - v + n]
        return b""

    fn = p["os"][osname]["2.0.101989"]["fn"]
    a = fn["FSC_BUILD"][0]
    body = read(a, 6300 if osname != "mac" else 5456)
    if osname == "mac":  # ldp x24, x23, [x22, #0x1e8] (x22 = the input), and bl to the grow
        words = struct.unpack_from(f"<{len(body) // 4}I", body)
        assert 0xA95EDED8 in words, osname
        bls = set()
        for i, w in enumerate(words):
            if w >> 26 == 0b100101:
                off = w & 0x3FFFFFF
                bls.add(a + 4 * i + 4 * (off - ((off >> 25) << 26)))
        assert fn["FSC_GROW"][0] in bls, osname
        checked.append(osname)
        continue
    # the input (rsi on Linux, rdx kept in rbx on Windows) read at +0x1f0 and +0x1e8
    if osname == "linux":
        assert (
            b"\x4c\x8b\xad\xf0\x01\x00\x00" in body and b"\x48\x8b\x8d\xe8\x01\x00\x00" in body
        )  # [rbp+0x1f0], [rbp+0x1e8]
    else:
        assert (
            b"\x4c\x8b\xbb\xf0\x01\x00\x00" in body and b"\x48\x8b\x8b\xe8\x01\x00\x00" in body
        )  # [rbx+0x1f0], [rbx+0x1e8]
    keys = set()
    for i in range(len(body) - 7):  # lea r, [rip+x]: the strings it loads
        if body[i] in (0x48, 0x4C) and body[i + 1] == 0x8D and body[i + 2] & 0xC7 == 0x05:
            s = read(a + i + 7 + struct.unpack_from("<i", body, i + 3)[0], 18)
            keys.add(bytes(s))
    assert any(k.startswith(b"COPY_ID_MESSAGE") for k in keys), osname
    assert any(k.startswith(b"SEARCH_WITH_GOOGLE") for k in keys), osname
    assert not any(k.startswith(b"MessageContextMenu") for k in keys), osname
    grow, calls = fn["FSC_GROW"][0], set()
    for i in range(len(body) - 6):
        if body[i] == 0xE8:  # call rel32
            calls.add(a + i + 5 + struct.unpack_from("<i", body, i + 1)[0])
        elif body[i : i + 2] == b"\xff\x15":  # call [rip+x]: a slot Linux relocates
            calls.add(a + i + 6 + struct.unpack_from("<i", body, i + 2)[0])
    if osname == "linux":
        assert any(mem.find(struct.pack("<QQq", c, 8, grow)) >= 0 for c in calls if 0 < c < 1 << 63), osname
    else:
        assert grow in calls, osname
    checked.append(osname)
print("FullSearchContext native ok" + (f" (search result menu: {', '.join(checked)})" if checked else ""))
