# SPDX-License-Identifier: GPL-3.0-or-later
"""SecretRingToneEnabler: the address table on every OS, the onlySnow patches (inside the picker, same
lengths) and the onlySnow file."""

import os
import pathlib
import re
import sys
import tempfile

os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
import check_native  # noqa: E402
from native_c import NATIVE  # noqa: E402

from parity_common import P  # noqa: E402

p = check_native.native_plugins()["secret_ring_tone"]
assert p["name"] == "SecretRingToneEnabler" and set(p["os"]) == {"linux", "windows", "mac"}
pick = {}
for osname, tables in p["os"].items():
    t = tables["2.0.101989"]
    assert set(t["fn"]) == {"SR_PICK"} and not t["start"] and len(t["patch"]) == 1
    a, n, _h = t["fn"]["SR_PICK"]
    assert n > 0x100, f"{osname}: the picker is checked whole"
    pick[osname] = (a, n)
    for at, frm, to in t["patch"]:
        assert a <= at and at + len(frm) <= a + n and len(frm) == len(to)

hdr = (NATIVE.parent.parent / "plugins" / "secret_ring_tone" / "native.addr.h").read_text(encoding="utf-8")
snow_src = hdr[hdr.index("SR_SNOW[]") : hdr.index("SR_BUILDS[]")]
snow = {}
for osname, body in zip(
    *[iter(re.split(r"^#(?:el)?if NATIVE_(LINUX|WINDOWS|MAC)\b.*$", snow_src, flags=re.M)[1:])] * 2, strict=False
):
    body = body.split("\n#endif")[0]
    snow[osname.lower()] = [
        (
            int(m.group(1), 16),
            check_native.c_bytes(check_native._args(body, m.end() - 1)),
            check_native.c_bytes(check_native._args(body, body.index("TO(", m.end()) + 2)),
        )
        for m in re.finditer(r"\{(0x[0-9a-fA-F]+),\s*FROM\(", body)
    ]
assert set(snow) == {"linux", "windows", "mac"}
for osname, patches in snow.items():
    a, n = pick[osname]
    assert len(patches) == 2, osname
    for at, frm, to in patches:
        assert a <= at and at + len(frm) <= a + n and len(frm) == len(to) and frm != to, (osname, hex(at))

# only on a machine that has the Phoenix binaries: the bytes each patch expects
BIN = pathlib.Path.home() / "Downloads/oncord-work-unzip/oncord-work"
for osname, rel in (
    ("linux", "dl-phx-linux/discord-phoenix"),
    ("windows", "dl-phx-win/Discord.exe"),
    ("mac", "dl-phx-mac/Discord"),
):
    exe = BIN / rel
    if not exe.exists():
        continue
    import mmap

    with open(exe, "rb") as f:
        m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        loads = {"linux": check_native.elf_loads, "windows": check_native.pe_loads, "mac": check_native.macho_loads}[
            osname
        ](m)

        def read(va, n):
            for v, o, sz in loads:
                if v <= va and va + n <= v + sz:
                    return m[o + va - v : o + va - v + n]
            return b""

        for at, frm, _to in snow[osname] + p["os"][osname]["2.0.101989"]["patch"]:
            assert read(at, len(frm)) == frm, (osname, hex(at))

src = (NATIVE.parent.parent / "plugins" / "secret_ring_tone" / "native.c").read_text(encoding="utf-8")
assert 'native_on("SecretRingToneEnabler")' in src and "native_patch_all(b)" in src

sr = P["SecretRingToneEnabler"]
assert sr.NATIVE is True and sr.RESTART_NEEDED is True and sr.DESCRIPTION
FILE = pathlib.Path(os.environ["XDG_CONFIG_HOME"]) / "oncord" / "native-secret-ring-tone.txt"
assert FILE.read_text(encoding="utf-8") == "@onlySnow\t0\n"
sr.SETTINGS.set("onlySnow", "on")
assert FILE.read_text(encoding="utf-8") == "@onlySnow\t1\n"
sr.SETTINGS.set("onlySnow", "off")
assert FILE.read_text(encoding="utf-8") == "@onlySnow\t0\n"
# plugins are imported before the settings are wired up: the file gets the saved value after that
import time

import oncord_api  # noqa: E402

real = oncord_api.hooks["settings"]
oncord_api.hooks["save_config"]("SecretRingToneEnabler", {"onlySnow": True})
oncord_api.hooks["settings"] = dict
sr.FILE.write_when_ready(sr._write)
assert FILE.read_text(encoding="utf-8") == "@onlySnow\t0\n"
oncord_api.hooks["settings"] = real
for _ in range(100):
    if FILE.read_text(encoding="utf-8") == "@onlySnow\t1\n":
        break
    time.sleep(0.02)
assert FILE.read_text(encoding="utf-8") == "@onlySnow\t1\n"
print("SecretRingToneEnabler native ok")
