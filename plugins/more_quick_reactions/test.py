# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
import native_c

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native


def function(src, name):
    """The text of `static ... name(...) {...}` in src (braces matched)."""
    m = re.search(r"^static [^\n;]*\b" + re.escape(name) + r"\(", src, re.M)
    assert m, name
    i, depth = src.index("{", m.end()), 0
    for j in range(i, len(src)):
        depth += {"{": 1, "}": -1}.get(src[j], 0)
        if depth == 0:
            return src[m.start() : j + 1]
    raise AssertionError(name)


p = check_native.native_plugins()["more_quick_reactions"]
assert p["name"] == "MoreQuickReactions"
assert set(p["os"]) == {"linux", "windows", "mac"}
for osname, tables in p["os"].items():
    ((addr, frm, to),) = tables["2.0.101989"]["patch"]
    if osname == "mac":
        (w,) = struct.unpack("<I", frm)
        assert w & 0x7FE00000 == 0x52800000 and (w >> 5) & 0xFFFF == 3, hex(w)  # movz wN, #3
        assert (struct.unpack("<I", to)[0] >> 5) & 0xFFFF == 5
    else:
        assert frm[:2] == b"\x48\xc7" and frm[-4:] == b"\x03\0\0\0", frm.hex()  # mov qword [r + d8], 3
        assert to[-4:] == b"\x05\0\0\0"

src = (ROOT / "plugins" / "more_quick_reactions" / "native.c").read_text(encoding="utf-8")
py = (ROOT / "plugins" / "more_quick_reactions" / "plugin.py").read_text(encoding="utf-8")
assert '"reactionCount"' in py and '"default": 5' in py and "RESTART_NEEDED = True" in py

cc = next((c for c in ("cc", "gcc", "clang") if shutil.which(c)), None)
if not cc:
    print("MoreQuickReactions: table ok; no C compiler, C half skipped")
    sys.exit(0)

HARNESS = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#define NATIVE_MAC %(mac)d
#include <sys/stat.h>
#include <time.h>
#define LOG(...) do {} while (0)
%(state)s
#define MQR_DEFAULT 5
#define MQR_MOST 20
%(count)s
%(encode)s
int main(int argc, char **argv) {
    snprintf(state_path, sizeof state_path, "%%s", argv[1]);
    printf("%%d\n", mqr_count());
    uint8_t x86[8] = {0x48, 0xc7, 0x46, 0x20, 3, 0, 0, 0}, a64[4] = {0x68, 0x00, 0x80, 0x52}, out[8];
    if (NATIVE_MAC) { mqr_encode(a64, 4, 12, out); for (int i = 0; i < 4; i++) printf("%%02x", out[i]); }
    else { mqr_encode(x86, 8, 12, out); for (int i = 0; i < 8; i++) printf("%%02x", out[i]); }
    printf("\n");
    return 0;
}
"""
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    d = pathlib.Path(d)
    state = d / "native-state.txt"
    for mac in (0, 1):
        c = d / f"t{mac}.c"
        c.write_text(
            native_c.COMPAT
            + HARNESS
            % {
                "mac": mac,
                "state": native_c.FILES + (ROOT / "preload" / "core" / "state.c").read_text(encoding="utf-8"),
                "count": function(src, "mqr_count"),
                "encode": function(src, "mqr_encode"),
            }
        )
        exe = d / f"t{mac}"
        subprocess.run(
            [cc, "-std=gnu11", "-Wall", "-Wno-unused-function", "-Wno-unused-variable", "-o", str(exe), str(c)],
            check=True,
        )

        def run(text):
            if text is None:
                state.unlink(missing_ok=True)
            else:
                state.write_text(text)
            return subprocess.run([str(exe), str(state)], capture_output=True, text=True, check=True).stdout.split()

        assert run(None)[0] == "5"  # no file: the default
        line = "%MoreQuickReactions\treactionCount\tnumber\t{}\tReaction count\tHow many\t\n"
        assert run("MoreQuickReactions\t1\tx\n" + line.format(8))[0] == "8"
        assert run(line.format("8.0"))[0] == "8"  # a float as Python may write it
        assert run(line.format(99))[0] == "20"  # at most 20
        assert run(line.format("123456789012"))[0] == "20"  # however long
        assert run(line.format(0))[0] == "1"  # at least 1
        assert run(line.format("x"))[0] == "5"  # not a number: the default
        assert run("%Other\treactionCount\tnumber\t9\n")[0] == "5"
        enc = run(None)[1]
        if mac:
            assert enc == struct.pack("<I", 0x52800008 | 12 << 5).hex(), enc  # mov w8, #12
        else:
            assert enc == "48c746200c000000", enc
print("MoreQuickReactions native ok")
