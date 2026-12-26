# SPDX-License-Identifier: GPL-3.0-or-later
"""preload/native/plugins.list: each native plugin is listed once and registered under its Python NAME, and its tables
are well formed on every OS. tests/check_native.py checks the addresses."""

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import check_native

NATIVE = ROOT / "preload" / "native"
listed = re.findall(
    r'^#include "\.\./\.\./plugins/(\w+)/native\.c"', (NATIVE / "plugins.list").read_text(encoding="utf-8"), re.M
)
assert listed, "plugins.list lists no plugin"
assert listed == sorted(listed), f"plugins.list isn't sorted: {listed}"
assert len(set(listed)) == len(listed), "a plugin is listed twice"
on_disk = {p.parent.name for p in (ROOT / "plugins").glob("*/native.addr.h")}
assert on_disk == set(listed), f"not in plugins.list: {on_disk - set(listed)}; missing files: {set(listed) - on_disk}"


# read with ast, since importing a plugin.py needs the proxy's modules
class Stub:
    pass


py = {}
SHARED = "".join(h.read_text(encoding="utf-8") for h in (ROOT / "preload/native").glob("*.h"))

for path in (ROOT / "plugins").glob("*/plugin.py"):
    consts = {}
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    consts[t.id] = node.value.value
    if consts.get("NATIVE") is True:
        py[path.parent.name] = stub = Stub()
        stub.__dict__.update(consts)

plugins = check_native.native_plugins()
known = (
    {v for v, _ in check_native.BUILDS}
    | {v for v, _ in check_native.MAC_BUILDS}
    | {v for v, _ in check_native.WIN_BUILDS}
    | {v for v, _ in check_native.OTHER.values()}
)
for stem, p in plugins.items():
    assert p["name"], (
        f'{stem}.c: no NATIVE_PLUGIN(var, "Name", builds, nfn, ndata, install); line (or NATIVE_PATCH_PLUGIN)'
    )
    var = p["var"]
    assert re.search(r"#undef NATIVE_PLUGINS\s*\n#define NATIVE_PLUGINS \(&" + var + r"\)", p["code"]), (
        f"{stem}.c: end with #undef NATIVE_PLUGINS / #define NATIVE_PLUGINS (&{var})"
    )
    assert '#include "native.addr.h"' in p["code"], f"{stem}.c doesn't include {stem}.addr.h"
    assert stem in py, f"plugins/{stem}/plugin.py with NAME = {p['name']!r} and NATIVE = True is missing"
    assert py[stem].NAME == p["name"], f"{stem}: NAME {py[stem].NAME!r} in Python, {p['name']!r} in C"
    assert getattr(py[stem], "DESCRIPTION", ""), f"plugins/{stem}/plugin.py has no DESCRIPTION"
    assert p["os"], f"{stem}.addr.h has no #if NATIVE_LINUX / #elif NATIVE_WINDOWS / #elif NATIVE_MAC section"
    assert re.search(r"^\s*\{0\},\s*$", p["addr"], re.M), f"{stem}.addr.h: end its table with {{0}},"
    for osname, tables in p["os"].items():
        for version, t in tables.items():
            where = f"{stem}.addr.h {osname} {version}"
            assert version in known, f"{where}: not a build oncord knows ({sorted(known)})"
            assert t["fn"] or t["patch"], f"{where}: no functions or patches"
            for name, (addr, length, _h) in {**t["fn"], **t["data"]}.items():
                assert addr and 0 < length <= 0x4000, f"{where}: {name} {addr:#x} {length:#x}"
            for name, b in t["start"].items():
                assert name in t["fn"], f"{where}: START for {name}, which isn't in .fn"
                if osname == "mac":
                    assert len(b) == 16, f"{where}: {name}: arm64 hooks move exactly 16 bytes, not {len(b)}"
                else:
                    # hook_call() and hook_branch() move the call or jump after these bytes too (5 or 6 more)
                    least = 9 if re.search(rf"hook_(call|branch)\(NATIVE_AT\(b, {name}\)", p["code"] + SHARED) else 14
                    assert len(b) >= least, f"{where}: {name}: too few bytes to move for a hook: {len(b)}"
            for addr, frm, to in t["patch"]:
                assert frm and len(frm) == len(to), f"{where}: patch at {addr:#x}: FROM and TO differ in length"
                assert frm != to, f"{where}: patch at {addr:#x} changes nothing"
                if osname == "mac":
                    assert addr % 4 == 0 and len(frm) % 4 == 0, f"{where}: patch at {addr:#x}: not whole arm64 words"

for stem in py:
    assert stem in plugins, (
        f"plugins/{stem}/plugin.py says NATIVE = True, but plugins/{stem}/native.c isn't in plugins.list"
    )

# A function can be hooked once, so two plugins that hook the same one do it through a shared header: their rows
# then have the same name after the prefix. ForceOwnerCrown leaves its rows to member_list.h (ml_before_row).
hooked = {}
for stem, p in plugins.items():
    for osname, tables in p["os"].items():
        for version, t in tables.items():
            for name in t["start"]:
                if (stem, name.split("_", 1)[1][:3]) != ("force_owner_crown", "ROW"):
                    hooked.setdefault((osname, version, t["fn"][name][0]), set()).add(name.split("_", 1)[1])
twice = {where: names for where, names in hooked.items() if len(names) > 1}
assert not twice, f"hooked by plugins that don't know of each other: {twice}"

print(
    f"{len(plugins)} native plugins:", ", ".join(f"{p['name']} ({'/'.join(sorted(p['os']))})" for p in plugins.values())
)
