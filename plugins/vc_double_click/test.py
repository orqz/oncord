# SPDX-License-Identifier: GPL-3.0-or-later
"""VoiceChatDoubleClick: the address table on every OS, and native.c's click code with stand-ins for
Phoenix's functions."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native
from native_c import NATIVE, defines, function, run

p = check_native.native_plugins()["vc_double_click"]
assert p["name"] == "VoiceChatDoubleClick" and set(p["os"]) == {"linux", "windows", "mac"}
for osname, tables in p["os"].items():
    t = tables["2.0.101989"]
    assert set(t["fn"]) == {"VDC_SIDEBAR", "VDC_NAVIGATE"} and set(t["start"]) == {"VDC_SIDEBAR"}
    assert t["fn"]["VDC_NAVIGATE"][1] > 0x40, f"{osname}: navigate is checked whole (the flag's meaning)"
    assert t["fn"]["VDC_SIDEBAR"][1] < 0x40, f"{osname}: the wrapper is checked whole"

src = (NATIVE.parent.parent / "plugins" / "vc_double_click" / "native.c").read_text(encoding="utf-8")
hdr = (NATIVE.parent.parent / "plugins" / "vc_double_click" / "native.addr.h").read_text(encoding="utf-8")
py = (ROOT / "plugins" / "vc_double_click" / "plugin.py").read_text(encoding="utf-8")
assert "RESTART_NEEDED = False" in py and 'native_on("VoiceChatDoubleClick")' in src
# the navigation is the only Phoenix function it calls: it never joins by itself
assert src.count("NATIVE_AT(") == 1 and "NATIVE_AT(vdc_b, VDC_NAVIGATE)" in src

HARNESS = r"""
#include <stdio.h>
#include <stdint.h>
#include <string.h>
%(defs)s
typedef void (*vdc_nav_fn)(void *nav, uint64_t channel, int join, void *x, void *cx);
typedef void (*vdc_side_fn)(void *nav, uint64_t channel, uint8_t source, void *x, void *cx);
static int on = 1; static long long clock_ms;
#define native_on(n) on
#define oncord_now_ms() clock_ms
#define NATIVE_AT(b, i) ((void)(b), (void *)fake_nav)
static void *vdc_b;
static uint8_t nav[0x1000];
static char log_[4096];
static void fake_nav(void *n, uint64_t ch, int join, void *x, void *cx) {
    char s[64]; snprintf(s, sizeof s, "nav(%%lu,j%%d,s%%d,%%s) ", (unsigned long)ch, join, ((uint8_t *)n)[VDC_SOURCE], x == (void *)7 && cx == (void *)9 ? "ok" : "bad");
    strcat(log_, s);
}
static void fake_orig(void *n, uint64_t ch, uint8_t src, void *x, void *cx) {
    char s[64]; snprintf(s, sizeof s, "orig(%%lu,s%%d) ", (unsigned long)ch, src); strcat(log_, s); (void)n; (void)x; (void)cx;
}
static vdc_side_fn vdc_orig = fake_orig;
static uint64_t vdc_last;
static long long vdc_last_ms;
%(click)s
%(hook)s
int main(void) {
    char line[256];
    nav[VDC_SOURCE] = 2;
    while (fgets(line, sizeof line, stdin)) {          // "<ms> <channel> [off]"
        long long t; unsigned long ch; char w[8] = "";
        if (sscanf(line, "%%lld %%lu %%7s", &t, &ch, w) < 2) continue;
        clock_ms = t; on = strcmp(w, "off") != 0;
        vdc_hook(nav, ch, 5, (void *)7, (void *)9);
        if (nav[VDC_SOURCE] != 2 && on) strcat(log_, "SOURCE-LEFT ");
    }
    printf("%%s\n", log_);
    return 0;
}
"""
code = HARNESS % {
    "defs": defines(hdr, "VDC_SOURCE") + "\n" + defines(src, "VDC_WINDOW_MS"),
    "click": function(src, "vdc_click"),
    "hook": function(src, "vdc_hook"),
}


def clicks(*seq):
    out = run(code, stdin="".join(" ".join(map(str, c)) + "\n" for c in seq))
    return None if out is None else out.split()


if clicks((0, 1)) is None:
    print("VoiceChatDoubleClick: table ok; no C compiler, C half skipped")
    sys.exit(0)
# one click: opens (j0) with the source byte set during the call
assert clicks((1000, 42)) == ["nav(42,j0,s5,ok)"]
# a double click: open, then join; a third click starts over
assert clicks((1000, 42), (1300, 42), (1400, 42)) == ["nav(42,j0,s5,ok)", "nav(42,j1,s5,ok)", "nav(42,j0,s5,ok)"]
# too slow: two single clicks
assert clicks((1000, 42), (1501, 42)) == ["nav(42,j0,s5,ok)", "nav(42,j0,s5,ok)"]
assert clicks((1000, 42), (1500, 42))[1] == "nav(42,j1,s5,ok)"
# another channel in between: never a join
assert clicks((1000, 42), (1100, 43), (1200, 42)) == ["nav(42,j0,s5,ok)", "nav(43,j0,s5,ok)", "nav(42,j0,s5,ok)"]
# a clock going back never makes a double click
assert clicks((1000, 42), (900, 42)) == ["nav(42,j0,s5,ok)", "nav(42,j0,s5,ok)"]
# off: Phoenix's own wrapper, untouched (it joins on one click itself)
assert clicks((1000, 42, "off"), (1100, 42, "off")) == ["orig(42,s5)", "orig(42,s5)"]
print("VoiceChatDoubleClick native ok")
