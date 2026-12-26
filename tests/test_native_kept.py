# SPDX-License-Identifier: GPL-3.0-or-later
"""The places kept for the next start (preload/core/kept.c): used only in the same program, and only where the code is
still the same. Whatever is in the file, nothing outside the program is read."""

import re
import subprocess
import sys
import tempfile
from pathlib import Path

from native_c import CC, CORE

if not CC or sys.platform != "linux":
    print("skipped: needs a C compiler on Linux")
    sys.exit(0)

find = (CORE / "find.c").read_text(encoding="utf-8")
find = re.sub(r"#if FIND_OS == 1\n#include.*?#endif\n", "", find, count=1, flags=re.S)
find = re.sub(r"static int find_all\(int ms\) \{.*", "static int find_all(int ms);", find)

PROGRAM = r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static uint8_t image[0x2000];
static uintptr_t base, code_start = 0x1000, code_end = 0x1100;
static int mem_read(void *out, const void *p, size_t n) {
    uintptr_t a = (uintptr_t)p - base;
    return a < sizeof image && n <= sizeof image - a ? memcpy(out, p, n), 1 : 0;
}
static long long oncord_now_ms(void) { return 0; }
static void read_ahead(const void *p, size_t n) { (void)p, (void)n; }
static uint64_t fnv1a(const uint8_t *p, size_t n) {
    uint64_t h = 0xcbf29ce484222325ull;
    while (n--) h = (h ^ *p++) * 0x100000001b3ull;
    return h;
}
static void path_of(char *out, size_t n, const char *file) { snprintf(out, n, "%s", file); }
#define FIND_OS 1
#define FIND_LOW 0
#define FIND_BASE "1"
#define OTHER_BASE "2"
#define FIND_ID 5ull
#define OTHER_ID 6ull
#define TABLES(p) \
    static struct print p##PRINTS[2]; static const struct use p##USES[1]; static const struct near p##NEAR[1]; \
    static struct thing p##THINGS[2]; static const struct fix p##FIXES[1]; static const uint8_t p##FIELDS[1];
#include "find.c"
#include "kept.c"
static int searches;
static int find_all(int ms) {
    set->print_at[1] = 0x1040;
    set->thing_at[1] = 0x600;
    return searches++, ms > 0;
}
static void start(const char *what) {   // a new Phoenix
    memset(places, 0, sizeof places);
    set->print_at[1] = set->thing_at[1] = 0;
    searches = 0;
    kept_read();
    int ok = places_known(1);
    printf("%s: %d %d %x %x\n", what, searches, ok, (unsigned)set->print_at[1], (unsigned)set->thing_at[1]);
}
static void damage(long at_, int cut) {
    static uint8_t b[sizeof places];
    FILE *f = fopen(kept_path, "rb");
    size_t n = fread(b, 1, sizeof b, f);
    fclose(f);
    if (!cut) b[at_] ^= 1;
    f = fopen(kept_path, "wb");
    fwrite(b, 1, cut ? (size_t)at_ : n, f);
    fclose(f);
}
int main(void) {
    base = (uintptr_t)image;
    for (size_t i = 0; i < sizeof image; i++) image[i] = (uint8_t)(i * 7 + i / 256);
    struct print p = {.at = 0x40, .size = 32, .alone = 1, .fnv = fnv1a(image + 0x1040, 32)};
    memcpy(&p.head, image + 0x1040, 8);
    struct thing t = {.at = 0x99, .n = 4};
    memcpy(t.bytes, image + 0x600, 4);
    FIND_PRINTS[1] = p;
    FIND_THINGS[1] = t;
    start("first");
    kept_write();
    start("next");
    set = &SETS[1];
    start("the other set");
    set = SETS;
    uint8_t *byte[] = {image + 0x1045, image + 0x601, image + 9};
    const char *name[] = {"other code", "other data", "another program"};
    for (int i = 0; i < 3; i++) {
        *byte[i] ^= 1;
        start(name[i]);
        *byte[i] ^= 1;
    }
    damage(16, 0);
    start("damaged");
    damage(16, 0);
    start("whole again");
    damage(40, 1);
    start("cut off");
    uint64_t far[] = {0x10f0, 0x2000, 1ull << 40, ~0ull};
    for (int k = 0; k < 2; k++)
        for (int i = 0; i < 4; i++) {
            places[1] = 1;
            kept_places()[1] = k ? 0x1040 : far[i];
            kept_places()[3] = k ? far[i] : 0x600;
            kept_write();
            start(k ? "data outside" : "code outside");
        }
    return 0;
}
"""
USED, SEARCHED = ": 0 1 1040 600", ": 1 1 1040 600"
with tempfile.TemporaryDirectory() as d:
    tables = "TABLES(FIND_)\nTABLES(OTHER_)\n"
    head, rest = find.split("#define COUNT(a)", 1)
    Path(d, "find.c").write_text(f"{head}{tables}#define COUNT(a){rest}", encoding="utf-8")
    Path(d, "kept.c").write_text((CORE / "kept.c").read_text(encoding="utf-8"), encoding="utf-8")
    Path(d, "t.c").write_text(PROGRAM, encoding="utf-8")
    subprocess.run([CC, "-g", "-O1", "-w", "-fsanitize=address,undefined", "-o", "t", "t.c"], cwd=d, check=True)
    r = subprocess.run(["./t"], cwd=d, capture_output=True, text=True)
assert r.returncode == 0 and "runtime error" not in r.stderr, r.stderr
assert r.stdout.splitlines() == [
    "first" + SEARCHED,
    "next" + USED,
    "the other set" + SEARCHED,
    *(name + SEARCHED for name in ("other code", "other data", "another program", "damaged")),
    "whole again" + USED,
    "cut off" + SEARCHED,
    *["code outside" + SEARCHED] * 4,
    *["data outside" + SEARCHED] * 4,
], r.stdout
print("native kept ok")
