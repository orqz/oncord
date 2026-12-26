# SPDX-License-Identifier: GPL-3.0-or-later
"""Every native plugin's table has what native_misfit() (preload/native/plugins.h) wants, on every system: with a row
missing the plugin stays off, and only dll.log says so."""

import copy
import subprocess
import tempfile
from pathlib import Path

import check_native
import native_c

every = [
    (f"{stem} ({r['var']}) on {osname}", r, t)
    for stem, p in check_native.native_plugins().items()
    for r in p["all"]
    for osname, tables in r["os"].items()
    for t in tables.values()
]
assert len(every) > 200 and {"send_timestamps_window", "review_db_profile"} <= {r["var"] for _, r, _ in every}
wrong = [f"{where}: {', '.join(bad)}" for where, r, t in every if (bad := check_native.misfit(r, t))]
assert not wrong, "\n".join(wrong)

CANARY = (native_c.NATIVE.parent / "core" / "builds_canary.h").read_text(encoding="utf-8")
# an optional row that a system's older build has isn't forgotten in a newer one: nothing else would say so
for stem, p in check_native.native_plugins().items():
    for r in p["all"]:
        for osname, tables in r["os"].items():
            builds = [set(t["fn"]) | t["away"] for v, t in sorted(tables.items()) if f'"{v}"' not in CANARY]
            for old, new in zip(builds, builds[1:], strict=False):
                assert old <= new, f"{stem} ({r['var']}) on {osname}: {old - new}"

# NOT_HERE is for a function that another system has
for where, r, t in every:
    elsewhere = {name for tables in r["os"].values() for other in tables.values() for name in other["fn"]}
    assert t["away"] <= elsewhere - set(t["fn"]), f"{where}: NOT_HERE for {t['away'] - elsewhere}"

where, r, t = next(x for x in every if x[1]["name"] == "VoiceMessages" and x[0].endswith("windows"))
assert t["away"] == {"DL_WAIT"} and r["fn"][-1] == "VM_DECODE", (t["away"], r["fn"])
for name, gone in (("DL_WAIT", "away"), ("VM_DESTROY", "fn"), ("CP_DROP", "fn")):
    less = copy.deepcopy(t)
    less[gone].remove(name) if gone == "away" else less[gone].pop(name)
    assert check_native.misfit(r, less) == [f"function {name} has no row"], name

CODE = r"""
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <assert.h>
#define LOG(...) (void)0
#define CODE(a) ((void *)(a))
#define ONCORD_NO_TABLES
static uintptr_t base, code_start, code_end;
static uint64_t fnv1a(const uint8_t *b, size_t n) { uint64_t h = n; while (n--) h = h * 31 + *b++; return h; }
@TABLES@
static int native_patch_fits(const struct native_patch *p) { return p->nfrom != 0; }
@MISFIT@
int main(void) {
    static uint8_t code[64] = {1, 2, 3, 4};
    code_start = (uintptr_t)code;
    code_end = code_start + sizeof code;
    const struct native_fn good = {code_start, 4, fnv1a(code, 4)};
    struct native_plugin p = {.nfn = 3};
    struct native_build b = {"1", .fn = {good, NOT_HERE, good}};
    assert(native_misfit(&p, &b) == -1);
    b.fn[1] = (struct native_fn){0};
    assert(native_misfit(&p, &b) == 1);
    b.fn[1] = (struct native_fn)NOT_HERE;
    b.fn[2].fnv++;
    assert(native_misfit(&p, &b) == 2);
    b.fn[2] = (struct native_fn){0};
    assert(native_misfit(&p, &b) == 2);
    p.nfn = 2;
    assert(native_misfit(&p, &b) == -1);
    return 0;
}
"""
if native_c.CC:
    src = (native_c.NATIVE / "plugins.h").read_text(encoding="utf-8")
    tables = src[src.index("#define NATIVE_MAX_FNS") : src.index("#define NATIVE_PLUGIN(")]
    code = CODE.replace("@TABLES@", tables).replace("@MISFIT@", native_c.function(src, "native_misfit"))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        c, exe = Path(d) / "m.c", Path(d) / "m.exe"
        c.write_text(code, encoding="utf-8")
        subprocess.run([native_c.CC, "-Wall", "-Wno-unused", str(c), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)
print(f"native misfit ok ({len(every)} tables)")
