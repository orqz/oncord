# SPDX-License-Identifier: GPL-3.0-or-later
"""AlwaysTrust: the address table on every OS, that native.c leaves the blocked-domain check alone, and the
options file. Which links then open can only be tested live, logged in."""

import os
import pathlib
import sys
import tempfile
import time

os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
import check_native  # noqa: E402
from native_c import NATIVE, function, run  # noqa: E402

from parity_common import P  # noqa: E402

p = check_native.native_plugins()["always_trust"]
assert p["name"] == "AlwaysTrust" and set(p["os"]) == {"linux", "windows", "mac"}
for osname, tables in p["os"].items():
    t = tables["2.0.101989"]
    assert set(t["fn"]) == {"AT_CLASSIFY"} and not t["start"], osname
    a, n, _h = t["fn"]["AT_CLASSIFY"]
    assert n > 0x800, osname
    assert len(t["patch"]) == 2, osname
    for at, frm, to in t["patch"]:
        assert a <= at and at + len(frm) <= a + n and len(frm) == len(to) and frm != to, (osname, hex(at))
        if osname == "mac":
            new = int.from_bytes(to, "little")
            assert new >> 26 in (0b000101,), hex(new)  # a plain b
            off = (new & 0x3FFFFFF) - (1 << 26 if new & (1 << 25) else 0)
            assert a <= at + 4 * off < a + n
        else:
            assert to[0] in (0xE9, 0xEB), (osname, to)  # a plain jmp
            rel = (
                int.from_bytes(to[1:5], "little", signed=True)
                if to[0] == 0xE9
                else int.from_bytes(to[1:2], "little", signed=True)
            )
            size = 5 if to[0] == 0xE9 else 2
            assert a <= at + size + rel < a + n
hdr = (NATIVE.parent.parent / "plugins" / "always_trust" / "native.addr.h").read_text(encoding="utf-8")
assert hdr.count("#define AT_NDOMAIN 1") == 1

src = (NATIVE.parent.parent / "plugins" / "always_trust" / "native.c").read_text(encoding="utf-8")
assert 'native_on("AlwaysTrust")' in src
assert "at_apply(b, 0, AT_NDOMAIN)" in src and "at_apply(b, AT_NDOMAIN, n)" in src

# what the options are with this text in the file, or without a file
OPTIONS = (
    "static const char *line;\n"
    "static const char *cr_read_opt(const char *file, const char *key, char *out, size_t n) {\n"
    "    const char *at = strstr(line, key);\n"
    "    if (!at) return NULL;\n"
    '    snprintf(out, n, "%c", at[strlen(key) + 1]);\n'
    "    return out;\n"
    "}\n" + function(src, "at_opt") + "\nint main(int argc, char **argv) {\n"
    '    line = argc > 1 ? argv[1] : "";\n'
    '    printf("%d%d", at_opt("domain"), at_opt("file"));\n'
    "    return 0;\n"
    "}\n"
)
for text, want in (("", "10"), ("domain 1 file 0", "10"), ("domain 0 file 1", "01")):
    assert run("#include <string.h>\n" + OPTIONS, text) in (want, None), text

at = P["AlwaysTrust"]
assert at.NATIVE is True and at.RESTART_NEEDED is True and at.DESCRIPTION
FILE = pathlib.Path(os.environ["XDG_CONFIG_HOME"]) / "oncord" / "native-always-trust.txt"
assert FILE.read_text(encoding="utf-8") == "@domain\t1\n@file\t0\n"  # the warning about files stays by default
at.SETTINGS.set("file", "on")
assert FILE.read_text(encoding="utf-8") == "@domain\t1\n@file\t1\n"
at.SETTINGS.set("file", "off")
assert FILE.read_text(encoding="utf-8") == "@domain\t1\n@file\t0\n"
at.SETTINGS.set("domain", "off")
assert FILE.read_text(encoding="utf-8") == "@domain\t0\n@file\t0\n"
at.SETTINGS.set("domain", "on")
at.SETTINGS.set("file", "on")
assert FILE.read_text(encoding="utf-8") == "@domain\t1\n@file\t1\n"
# plugins are imported before the settings are wired up, so the file gets the saved values only after that
import oncord_api  # noqa: E402

real = oncord_api.hooks["settings"]
oncord_api.hooks["save_config"]("AlwaysTrust", {"domain": False, "file": True})
oncord_api.hooks["settings"] = dict
at.FILE.write_when_ready(at._write)
assert FILE.read_text(encoding="utf-8") == "@domain\t1\n@file\t0\n"  # the defaults
oncord_api.hooks["settings"] = real
for _ in range(100):
    if FILE.read_text(encoding="utf-8") == "@domain\t0\n@file\t1\n":
        break
    time.sleep(0.02)
assert FILE.read_text(encoding="utf-8") == "@domain\t0\n@file\t1\n", "a saved choice stays"
print("AlwaysTrust native ok")
