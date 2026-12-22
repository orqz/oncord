# SPDX-License-Identifier: GPL-3.0-or-later

import os
import pathlib
import re
import struct
import sys
import tempfile
from urllib.parse import quote

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native
from native_c import NATIVE, defines, function, run

p = check_native.native_plugins()["character_counter"]
assert p["name"] == "CharacterCounter" and set(p["os"]) == {"linux", "windows", "mac"}
for osname, tables in p["os"].items():
    t = tables["2.0.101989"]
    assert set(t["fn"]) == {"CC_NEW", "CC_RENDER", "CC_ITOA", "CC_COLOR"} == set(t["start"]), osname
    assert t["fn"]["CC_RENDER"][1] > 0x400, f"{osname}: the node builder is checked whole (its call sites)"
    assert not t["patch"]

src = (NATIVE.parent.parent / "plugins" / "character_counter" / "native.c").read_text(encoding="utf-8")
addr = (NATIVE.parent.parent / "plugins" / "character_counter" / "native.addr.h").read_text(encoding="utf-8")
py = (ROOT / "plugins" / "character_counter" / "plugin.py").read_text(encoding="utf-8")
assert "RESTART_NEEDED = False" in py and '"colorEffects"' in py and '"default": True' in py
assert src.count("native_on(CC_NAME)") >= 2 and '#define CC_NAME "CharacterCounter"' in src
# if a later hook fails, the earlier ones must pass everything through
assert "cc_drawing = cc_orig_new && " in src and src.count("if (cc_drawing && ") == 3

rets = {
    k: re.search(k + r" \(NATIVE_LINUX \? (0x\w+) : NATIVE_WINDOWS \? (0x\w+) : (0x\w+)\)", addr).groups()
    for k in ("CC_ITOA_RET", "CC_COLOR_RET")
}
work = pathlib.Path(os.environ.get("ONCORD_PHX_DIR", pathlib.Path.home() / "Downloads/oncord-work-unzip/oncord-work"))
bins = {
    "linux": work / "dl-phx-linux/discord-phoenix",
    "windows": work / "dl-phx-win/Discord.exe",
    "mac": work / "dl-phx-mac/Discord",
}
checked = []
for i, osname in enumerate(("linux", "windows", "mac")):
    path = bins[osname]
    if not path.exists():
        continue
    fh = open(path, "rb")
    m = check_native.mmap.mmap(fh.fileno(), 0, access=check_native.mmap.ACCESS_READ)
    loads = {"linux": check_native.elf_loads, "windows": check_native.pe_loads, "mac": check_native.macho_loads}[
        osname
    ](m)

    def read(va, n, loads=loads, m=m):
        for v, o, sz in loads:
            if v <= va and va + n <= v + sz:
                return m[o + va - v : o + va - v + n]
        return b""

    t = p["os"][osname]["2.0.101989"]["fn"]
    render = t["CC_RENDER"]
    for key, fn in (("CC_ITOA_RET", "CC_ITOA"), ("CC_COLOR_RET", "CC_COLOR")):
        ret = int(rets[key][i], 16)
        assert render[0] < ret < render[0] + render[1], (osname, key)
        target = t[fn][0]
        if osname == "mac":
            (w,) = struct.unpack("<I", read(ret - 4, 4))
            off = (w & 0x3FFFFFF) - ((w & 0x2000000) << 1)
            assert w >> 26 == 0x25 and ret - 4 + off * 4 == target, (osname, key, hex(w))  # bl target
        else:
            b5 = read(ret - 5, 5)
            if b5[0] == 0xE8:
                assert ret + struct.unpack("<i", b5[1:])[0] == target, (osname, key)
            else:
                b6 = read(ret - 6, 6)
                assert b6[:2] == b"\xff\x15", (osname, key, b6.hex())  # call [GOT slot]
        checked.append(f"{osname} {key}")

HARNESS = r"""
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#define CC_NAME "CharacterCounter"
%(defs)s
%(fns)s
int main(int argc, char **argv) {
    for (int i = 1; i < argc; i++) {   // %%XX -> the byte: Windows changes other letters on the command line
        char *to = argv[i];
        for (const char *at = to; *at; at++) {
            unsigned byte;
            if (*at == '%%' && sscanf(at + 1, "%%2x", &byte) == 1) { *to++ = (char)byte; at += 2; }
            else *to++ = *at;
        }
        *to = 0;
    }
    const char *what = argv[1];
    if (!strcmp(what, "units")) { printf("%%zu\n", cc_units((const uint8_t *)argv[2], strlen(argv[2]))); return 0; }
    if (!strcmp(what, "force")) {
        uint8_t v[0x48]; memset(v, 0xaa, sizeof v);
        uint64_t tag = strtoull(argv[2], NULL, 10); memcpy(v, &tag, 8);
        size_t limit = strtoull(argv[4], NULL, 10);
        cc_force(v, (const uint8_t *)argv[3], strlen(argv[3]), limit);
        uint64_t t, c, l; int64_t left; memcpy(&t, v, 8); memcpy(&left, v + 8, 8); memcpy(&l, v + 0x30, 8); memcpy(&c, v + 0x38, 8);
        if (t == 0xaaaaaaaaaaaaaaaaull || t == 2) printf("%%llu\n", (unsigned long long)t);
        else printf("%%llu %%lld %%llu %%llu %%02x %%02x\n", (unsigned long long)t, (long long)left, (unsigned long long)l, (unsigned long long)c, v[0x28], v[0x40]);
        return 0;
    }
    if (!strcmp(what, "text")) { char b[48]; cc_text(b, sizeof b, strtoull(argv[2], NULL, 10), strtoull(argv[3], NULL, 10)); printf("%%s\n", b); return 0; }
    if (!strcmp(what, "tone")) { printf("%%08x\n", cc_tone(strtoull(argv[2], NULL, 10), strtoull(argv[3], NULL, 10))); return 0; }
    if (!strcmp(what, "effects")) { printf("%%d\n", cc_read_effects(argv[2])); return 0; }
    return 1;
}
"""
code = HARNESS % {
    "defs": defines(src, "CC_TAG", "CC_LEFT", "CC_EXTRA", "CC_LIMIT", "CC_COUNT", "CC_FLAIR", "CC_HIDDEN", "CC_SHOWN"),
    "fns": "\n".join(function(src, f) for f in ("cc_units", "cc_force", "cc_text", "cc_tone", "cc_read_effects")),
}
if run(code, "units", "a") is None:
    print("CharacterCounter: table ok; no C compiler, C half skipped")
    sys.exit(0)


def r(*a):
    return run(code, *(quote(str(x), safe="/:\\") for x in a)).strip()


# UTF-16 units, as Phoenix counts them
assert r("units", "hello") == "5"
assert r("units", "a\U0001f600") == "3"  # outside the BMP: two
assert r("units", "é") == "2"  # a combining mark: one more
assert r("units", "при") == "3"  # Cyrillic: one each
assert r("units", "\U0001f468‍\U0001f469") == "5"
# hidden with text: shown, with what Phoenix would have put there
assert r("force", "2", "hello", "2000") == "1 1995 2000 5 ff 00"
assert r("force", "2", "\U0001f600", "4000") == "1 3998 4000 2 ff 00"
assert r("force", "2", "", "2000") == "2"  # empty: still nothing
assert r("force", "1", "hello", "2000").startswith("1 -")  # shown by Phoenix already: untouched (0xaa..)
assert r("force", "0", "hello", "2000").startswith("0 -")  # the flair only: Phoenix's choice, untouched
assert r("text", "152", "2000") == "152/2000" and r("text", "2100", "2000") == "2100/2000"
# colours from half, three quarters and nine tenths
assert r("tone", "999", "2000") == "00000000"
assert r("tone", "1000", "2000") == "f0b232ff" and r("tone", "1499", "2000") == "f0b232ff"
assert r("tone", "1500", "2000") == "f57731ff" and r("tone", "1799", "2000") == "f57731ff"
assert r("tone", "1800", "2000") == "f23f43ff" and r("tone", "2500", "2000") == "f23f43ff"
assert r("tone", "5", "0") == "00000000"
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    st = pathlib.Path(d) / "native-state.txt"
    assert r("effects", st) == "1"
    st.write_text("CharacterCounter\t1\tx\n%CharacterCounter\tcolorEffects\tbool\t0\tColour effects\tdesc\t\n")
    assert r("effects", st) == "0"
    st.write_text("%CharacterCounter\tcolorEffects\tbool\t1\tColour effects\tdesc\t\n%Other\tcolorEffects\tbool\t0\n")
    assert r("effects", st) == "1"
print("CharacterCounter native ok" + (f" (call sites: {', '.join(checked)})" if checked else ""))
