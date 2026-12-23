# SPDX-License-Identifier: GPL-3.0-or-later
"""AlwaysAnimate's native part, compiled on its own: which patches each setting puts in, and when the banner's clock is
wound up again."""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import native_c  # noqa: E402

CODE = r"""
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define LOG(...) ((void)0)
struct patch { uintptr_t addr; const uint8_t *from, *to; size_t nfrom, nto; };
struct native_build { struct patch patch[8]; };
enum { AA_CLOCK };
enum { AA_ICONS = 3, AA_AVATARS = 4 };
static int on = 1, icons, avatars, banners, unfit = -1, refuses = -1;
static int native_on(const char *name) { return on && !strcmp(name, "AlwaysAnimate"); }
static int native_setting_on(const char *name, const char *key, int def) {
    assert(native_on(name) && !def);
    return !strcmp(key, "icons") ? icons : !strcmp(key, "avatars") ? avatars : !strcmp(key, "banners") && banners;
}
static uint8_t code[8];
static uintptr_t base;
static const struct native_build *built;
static int native_patch_fits(const struct patch *p) { return p - built->patch != unfit; }
static int native_poke(uint8_t *at, const uint8_t *with, size_t n) {
    if (at - code == refuses) return -1;
    memcpy(at, with, n);
    return 0;
}
static int asked, seen;
static void clock_(uint8_t *c, const void *motion, uint32_t moves, uint32_t shown, uint64_t now) {
    assert(motion == code && moves == 1 && shown == 1 && now == 10000);
    asked++;
    seen = c[0x10];
}
#define native_hook(b, i, f) ((void)(b), (void)(f), (void *)clock_)
#define NATIVE_PLUGIN(var, name, builds, nfn, ndata, install) typedef int var##_done
%s
static const char *put_in(int a, int i) {   // which of the five patches are in afterwards
    static const uint8_t was[1] = {'-'}, is[1] = {'x'};
    static char text[6];
    struct native_build b = {{{0}}};
    for (int k = 0; k < 5; k++) b.patch[k] = (struct patch){(uintptr_t)&code[k], was, is, 1, 1};
    built = &b, avatars = a, icons = i;
    memset(code, '-', sizeof code);
    aa_install(&b);
    memcpy(text, code, 5);
    return text;
}
static int still_seen(uint32_t plays, uint64_t until) {
    _Alignas(8) uint8_t c[0x18] = {0};
    memcpy(c, &plays, 4), memcpy(c + 8, &until, 8), c[0x10] = 1;
    aa_clock(c, code, 1, 1, 10000);
    return seen;
}
int main(void) {
    assert(!strcmp(put_in(0, 0), "xxx--"));
    assert(!strcmp(put_in(0, 1), "xxxx-"));
    assert(!strcmp(put_in(1, 0), "xxx-x"));
    assert(!strcmp(put_in(1, 1), "xxxxx"));
    unfit = 1;   // the first three go in together or not at all
    assert(!strcmp(put_in(1, 1), "---xx"));
    unfit = -1, refuses = 2;
    assert(!strcmp(put_in(0, 0), "-----"));
    refuses = -1, on = 0;
    assert(!strcmp(put_in(1, 1), "-----"));
    assert(still_seen(1, 10500));   // off: Phoenix's clock runs out
    on = 1;
    assert(still_seen(1, 10500) && still_seen(0, 0));
    banners = 1;
    assert(still_seen(1, 14000) && !still_seen(1, 10500) && !still_seen(0, 0));
    assert(asked == 6);
    puts("ok");
}
"""


def test_native():
    src = (ROOT / "plugins/always_animate/native.c").read_text(encoding="utf-8")
    src = re.sub(r"^#(include|undef|define NATIVE_PLUGINS) .*\n|^#undef .*\n", "", src, flags=re.M)
    assert native_c.run(CODE % src, sanitizer=None) in (None, "ok\n")


if __name__ == "__main__":
    test_native()
    print("AlwaysAnimate ok")
