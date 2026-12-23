# SPDX-License-Identifier: GPL-3.0-or-later
"""RoleColorEverywhere and mentions.h: the address table on every OS, and the hooks compiled with stand-ins
for Phoenix's markup walk, run push and resolver ({data, vtable}; slot 0x50 returns an Option<u32> in two
registers). Only a plain user mention inside a walk may change."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native
from native_c import KEEP, NATIVE, function, run

p = check_native.native_plugins()["role_color_everywhere"]
assert p["name"] == "RoleColorEverywhere" and set(p["os"]) == {"linux", "windows", "mac"}
for osname, tables in p["os"].items():
    t = tables["2.0.101989"]
    assert set(t["fn"]) == {"RCE_WALK", "RCE_RUN"} == set(t["start"]), osname
    assert all(n > 0x40 for _, n, _ in t["fn"].values()), f"{osname}: checked whole"

src = (NATIVE.parent.parent / "plugins" / "role_color_everywhere" / "native.c").read_text(encoding="utf-8")
py = (ROOT / "plugins" / "role_color_everywhere" / "plugin.py").read_text(encoding="utf-8")
assert "RESTART_NEEDED = False" in py and 'native_on("RoleColorEverywhere")' in src

FAKES = r"""
static void *the_walk, *the_run;
static int on = 1;
static int native_on(const char *n) { (void)n; return on; }
static uint8_t seen[MN_STYLE]; static const void *seen_ptr;
static void *fake_run(MN_PARAMS) { seen_ptr = a3; memcpy(seen, a3, MN_STYLE); return a0; }
static uint64_t link[8]; static uint8_t style[MN_STYLE];
static void *fake_walk(MN_PARAMS) {   // pushes one run, as the walk does for a mention
    ((mn_fwd_fn)the_run)(a4, "@x", (void *)2, style, link, 0, 0, 0, 0, 0, 0, 0);
    return a1;
}
struct two { uint64_t a, b; };
static uint64_t asked;
static struct two colour_of(uintptr_t data, uint64_t user) {   // Option<u32>: tag, value
    asked = user;
    struct two r = {0xdead00000000ull | (user == 7 ? 1 : 0), user == 7 ? 0xff00aa123456ull : 0x99};
    if (data != 0x5151) r.a = 0;
    return r;
}
static uintptr_t vtable[16];
static uintptr_t resolver[2];
"""
MAIN = r"""
static void check(int expect_changed, uint32_t rgb) {
    uint32_t v, c;
    memcpy(&v, seen + MN_VARIANT_AT, 4); memcpy(&c, seen + MN_COLOUR_AT, 4);
    if (expect_changed) {
        if (seen_ptr == style || v != MN_COLOURED || c != rgb) { printf("bad changed v=%u c=%x\n", v, c); exit(1); }
        for (int i = 0; i < MN_STYLE; i++)
            if ((i < MN_VARIANT_AT || i >= MN_VARIANT_AT + 4) && (i < MN_COLOUR_AT || i >= MN_COLOUR_AT + 4) && seen[i] != style[i]) { printf("byte %x\n", i); exit(1); }
    } else if (seen_ptr != style) { printf("bad: style replaced\n"); exit(1); }
}
int main(void) {
    struct native_build b;
    vtable[MN_COLOUR_SLOT / 8] = (uintptr_t)colour_of;
    resolver[0] = 0x5151; resolver[1] = (uintptr_t)vtable;
    for (int i = 0; i < MN_STYLE; i++) style[i] = (uint8_t)(0x40 + i);
    uint32_t plain = MN_PLAIN; memcpy(style + MN_VARIANT_AT, &plain, 4);
    if (rce_install_test(&b)) return 1;
    link[0] = 6; link[1] = 7;
    ((mn_fwd_fn)the_walk)(resolver, 0, 0, 0, (void *)0x77, 0, 0, 0, 0, 0, 0, 0);
    check(1, 0x123456);
    if (*mn_resolver()) { printf("resolver kept after the walk\n"); return 1; }
    link[1] = 8; ((mn_fwd_fn)the_walk)(resolver, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0); check(0, 0);     /* no colour */
    link[0] = 7; link[1] = 7; ((mn_fwd_fn)the_walk)(resolver, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0); check(0, 0);   /* @everyone */
    link[0] = 6; asked = 0;
    ((mn_fwd_fn)the_run)(0, "@x", (void *)2, style, link, 0, 0, 0, 0, 0, 0, 0); check(0, 0);   /* outside a walk */
    if (asked) { printf("asked outside a walk\n"); return 1; }
    on = 0; ((mn_fwd_fn)the_walk)(resolver, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0); check(0, 0); on = 1;   /* off */
    uint32_t role = MN_COLOURED; memcpy(style + MN_VARIANT_AT, &role, 4);
    ((mn_fwd_fn)the_walk)(resolver, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0); check(0, 0);   /* not a plain mention */
    memcpy(style + MN_VARIANT_AT, &plain, 4);
    resolver[0] = 0x1; ((mn_fwd_fn)the_walk)(resolver, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0); check(0, 0);   /* None */
    puts("ok");
    return 0;
}
"""
header = (NATIVE / "mentions.h").read_text(encoding="utf-8")
# fakes need MN_* from the header: header first, then fakes, then the plugin's callback
code = (
    r"""
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#define NATIVE_WINDOWS 0
#define LOG(...) ((void)0)
"""
    + KEEP
    + r"""
struct native_build { int x; };
static void *native_hook(const struct native_build *b, int i, void *detour);
"""
    + header
    + FAKES
    + r"""
static void *the_walk, *the_run;
static void *native_hook(const struct native_build *b, int i, void *detour) {
    (void)b; if (i == 0) { the_walk = detour; return (void *)fake_walk; } the_run = detour; return (void *)fake_run;
}
"""
    + function(src, "rce_style")
    + r"""
static int rce_install_test(const struct native_build *b) { return mn_hook_style(b, 0, 1, rce_style); }
"""
    + MAIN
)
out = run(code)
if out is None:
    print("RoleColorEverywhere: table ok; no C compiler, C half skipped")
    sys.exit(0)
assert out.strip() == "ok", out
print("RoleColorEverywhere native ok")
