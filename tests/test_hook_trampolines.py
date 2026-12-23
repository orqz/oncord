# SPDX-License-Identifier: GPL-3.0-or-later
"""hook() in preload/core/hook_x86.c: trampolines share 4 KB pages, and a full page must give way to a new
one. Calls 300 hooked functions through detour and trampoline. x86-64 Linux only."""

import pathlib
import platform
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from native_c import ROOT, run

if platform.machine() not in ("x86_64", "AMD64") or sys.platform != "linux":
    print("hook trampolines: x86-64 Linux only, skipped")
    sys.exit(0)
src = (ROOT / "preload" / "core" / "hook_x86.c").read_text(encoding="utf-8")
src = re.sub(r"#ifdef HAVE_THEME_START.*", "", src, flags=re.S)
HARNESS = r"""
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <sys/mman.h>
%(hook)s
static int detour(int x) { return x + 1000; }
int main(void) {
    enum { N = 300, SIZE = 32 };
    uint8_t *code = mmap(NULL, N * SIZE, PROT_READ | PROT_WRITE | PROT_EXEC, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    /* each: mov eax, edi; add eax, i; nop x 11; ret  (17 bytes moved: 2 + 5 + 10 nops) */
    for (int i = 0; i < N; i++) {
        uint8_t *f = code + i * SIZE;
        memset(f, 0x90, SIZE);
        f[0] = 0x89; f[1] = 0xf8; f[2] = 0x05; memcpy(f + 3, &i, 4); f[18] = 0xc3;
    }
    uint8_t expect[17];
    int bad = 0;
    for (int i = 0; i < N; i++) {
        uint8_t *f = code + i * SIZE;
        memcpy(expect, f, 17);
        int (*t)(int) = (int (*)(int))hook(f, expect, 17, (void *)detour);
        if (!t) { printf("hook %%d failed\n", i); return 1; }
        if (t(5) != 5 + i) bad++;
        if (((int (*)(int))f)(5) != 1005) bad++;
    }
    printf("bad %%d\n", bad);
    return 0;
}
"""
out = run(HARNESS % {"hook": src})
if out is None:
    print("hook trampolines: no C compiler, skipped")
    sys.exit(0)
assert out.strip() == "bad 0", out
print("hook trampolines ok")
