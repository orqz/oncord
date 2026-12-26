# SPDX-License-Identifier: GPL-3.0-or-later
"""The search for oncord's places in a Phoenix without tables (preload/core/find.c, found.c)."""

import platform
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools" / "re")]
import check_native
from native_c import CC

HEADERS = {
    "linux": ("preload/core/prints_linux.h", "preload/core/builds_linux.h"),
    "windows": ("windows/native_prints.h", "windows/native_builds.h"),
    "mac": ("macos/native_prints.h", "macos/native_builds.h"),
}
CANARY = {
    "linux": "preload/core/prints_canary_linux.h",
    "windows": "windows/native_prints_canary.h",
    "mac": "macos/native_prints_canary.h",
}
LOW = {"linux": 0, "windows": 0, "mac": 1 << 32}
CORE = {"linux": check_native.BUILDS, "windows": check_native.WIN_BUILDS, "mac": check_native.MAC_BUILDS}


def rows(text, kind):
    body = re.search(rf"struct {kind} \w+\[\] = \{{\n(.*?)^\}};", text, re.S | re.M)[1]
    return [[int(x, 0) for x in re.findall(r"0x[0-9a-f]+|-?\b\d+", ln)] for ln in body.splitlines()]


for system, prints, builds in [
    *((s, *files) for s, files in HEADERS.items()),
    *((s, file, None) for s, file in CANARY.items()),
]:
    text = (ROOT / prints).read_text(encoding="utf-8")
    base, low = re.search(r'_BASE "([\d.]+)"', text)[1], LOW[system]
    if builds:
        assert int(re.search(r"FIND_LOW (0x[0-9a-f]+)", text)[1], 16) == low
        table = (ROOT / builds).read_text(encoding="utf-8")
        known = re.findall(r'^    \{"([\d.]+)", \{$', table[table.index(" BUILDS[]") :], re.M)
        newest = max(known, key=lambda v: [int(x) for x in v.split(".")])
    else:
        newest = check_native.OTHER[system][0]
    assert base == newest, f"{prints} is from {base}, the tables know {newest}: run tools/re/prints.py on it"

    p, uses, near = rows(text, "print"), rows(text, "use"), rows(text, "near")
    things, fixes = rows(text, "thing"), rows(text, "fix")
    fields = len(re.findall("0x", text[text.index("_FIELDS[]") :]))
    assert len(p) < 1 << 16 and p == sorted(p), "find.c has 16 bits for a print's number"
    for r in p[1:]:
        assert r[2] + r[3] <= fields and r[4] + r[6] <= len(uses) and r[5] + r[7] <= len(near), r
    for u in uses[1:]:
        assert 0 < u[0] < len(p) and u[3] + 4 <= p[u[0]][1], u
    assert all(0 < n[0] < len(p) and n[1] for n in near[1:])
    spans = [(r[0], r[0] + r[1]) for r in p[1:]]
    exact = {t[0] for t in things[1:]}

    def there(a, spans=spans, exact=exact, low=low):
        return a - low in exact or any(s <= a - low < e for s, e in spans)

    assert all(there(f[0] + low) and (not f[3] or there(f[3] + low)) for f in fixes[1:]), system

    here = {int(row[1], 16) for row in dict(CORE[system] if builds else [check_native.OTHER[system]])[base]}
    for plugin in check_native.native_plugins().values():
        for r in plugin["all"]:
            t = r["os"].get(system, {}).get(base)
            if t:
                here |= {row[0] for kind in ("fn", "data") for row in t[kind].values()} | {p[0] for p in t["patch"]}
    here = {a for a in here if a}
    assert len(here) > (250 if builds else 50), (system, len(here))
    gone = sorted(hex(a) for a in here if not there(a))
    assert not gone, f"{prints} doesn't have {gone}: run tools/re/prints.py for {system}"

if CC and sys.platform == "linux" and platform.machine() == "x86_64":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        exe = Path(d) / "find"
        main = ROOT / "tools" / "re" / "find_main.c"
        subprocess.run(
            [CC, "-g", "-O1", "-w", "-DFIND_OS=1", "-fsanitize=address,undefined", "-o", exe, main], check=True
        )
        for seed in range(20):  # it searches itself: a program with other functions
            r = subprocess.run(
                [exe, exe, "--break", str(seed)], capture_output=True, text=True, stdin=subprocess.DEVNULL
            )
            assert r.returncode in (0, 1) and "runtime error" not in r.stderr, r.stderr

# In a Phoenix whose structs changed only these run: nothing of oncord's own, and of Phoenix's only their own
# functions.
found = (ROOT / "preload" / "core" / "found.c").read_text(encoding="utf-8")
alone = set(re.findall(r'"(\w+)"', re.search(r"ON_THEIR_OWN\[\] = \{(.*?)\};", found, re.S)[1]))
sources = {p: p.read_text(encoding="utf-8") for p in ROOT.glob("plugins/*/native.c")}
mine = {n: t for t in sources.values() for n in re.findall(r'NATIVE(?:_PATCH)?_PLUGIN\(\w+,\s*"(\w+)"', t)}
assert alone and alone <= set(mine), alone - set(mine)
for name in sorted(alone):
    code = re.sub(r"//[^\n]*", "", mine[name])
    used = set(re.findall(r"\bat\((\w+)\)", code)) - {"RUST_ALLOC"}
    assert not used and "B->" not in code, f"{name} uses oncord's own table {used}: not in ON_THEIR_OWN"
    headers = set(re.findall(r'#include "([^"]+)"', code)) - {"native.addr.h"}
    assert headers <= {f"../../preload/native/{h}.h" for h in ("mentions", "message_text", "chat_rows", "links")}, (
        name,
        headers,
    )
print("native find ok")
