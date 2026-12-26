// SPDX-License-Identifier: GPL-3.0-or-later
// Runs preload/core/find.c on a Phoenix program of any system, without starting it (tools/re/finder.py builds it).
//     find-linux PROGRAM < ADDRESSES       each address in the prints' base -> the one in PROGRAM (0: not found)
//     OTHER=1 find-linux ...               from the build in builds_canary.h instead
//     find-linux PROGRAM --break SEED      the same search with random bytes in its lists and code: it mustn't crash
#define _GNU_SOURCE
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/uio.h>
#include <time.h>
#include <unistd.h>

static uintptr_t base, code_start, code_end;
static uint64_t image_lo, image_hi;   // the memory that stands for the program
static int mem_read(void *out, const void *p, size_t n) {
    uint64_t a = (uintptr_t)p;
    if (a < base + image_lo || a > base + image_hi || n > base + image_hi - a) return 0;
    memcpy(out, p, n);
    return 1;
}
static void read_ahead(const void *p, size_t n) { (void)p, (void)n; }
static long long oncord_now_ms(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (long long)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}
#include "../../preload/core/find.c"

static uint8_t *file;
static size_t file_size;

static void die(const char *why) {
    fprintf(stderr, "%s\n", why);
    exit(2);
}
static const uint8_t *bytes(uint64_t off, uint64_t n) {
    if (off > file_size || n > file_size - off) die("the file is cut off");
    return file + off;
}
static void reserve(uint64_t lo, uint64_t hi) {
    if (hi <= lo || hi - lo > 1ull << 32) die("not a Phoenix program");
    void *m = mmap(NULL, hi - lo, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
    if (m == MAP_FAILED) die("no memory");
    base = (uintptr_t)m - lo;
    image_lo = lo;
    image_hi = hi;
}
static void put(uint64_t at_, uint64_t off, uint64_t n) {
    if (at_ < image_lo || at_ > image_hi || n > image_hi - at_) die("not a Phoenix program");
    memcpy((void *)(base + at_), bytes(off, n), n);
}

#if FIND_OS == 1
static void load(void) {
    const uint8_t *e = bytes(0, 64), *ph = bytes(rd64(e + 32), 56ull * (e[56] | e[57] << 8));
    int n = e[56] | e[57] << 8;
    uint64_t hi = 0, dyn = 0, ndyn = 0, rela = 0, size = 0;
    for (int i = 0; i < n; i++)
        if (rd32(ph + 56 * i) == 1 && rd64(ph + 56 * i + 16) + rd64(ph + 56 * i + 40) > hi)
            hi = rd64(ph + 56 * i + 16) + rd64(ph + 56 * i + 40);
    reserve(0, hi);
    for (int i = 0; i < n; i++) {
        const uint8_t *p = ph + 56 * i;
        if (rd32(p) == 2) dyn = rd64(p + 16), ndyn = rd64(p + 32) / 16;
        if (rd32(p) != 1) continue;
        put(rd64(p + 16), rd64(p + 8), rd64(p + 32));
        if (rd32(p + 4) & 1) code_start = rd64(p + 16), code_end = code_start + rd64(p + 40);
    }
    uint8_t d[24];
    for (uint64_t i = 0; i < ndyn && mem_read(d, IMG(dyn + 16 * i), 16); i++) {
        if (rd64(d) == 7) rela = rd64(d + 8);
        if (rd64(d) == 8) size = rd64(d + 8);
    }
    for (uint64_t i = 0; i < size / 24 && mem_read(d, IMG(rela + 24 * i), 24); i++) {
        uint64_t held = base + rd64(d + 16);
        if (rd64(d + 8) == 8 && rd64(d) <= image_hi - 8) memcpy((void *)(base + rd64(d)), &held, 8);
    }
}
#elif FIND_OS == 2
static void load(void) {
    uint64_t nt = rd32(bytes(0, 64) + 60);
    const uint8_t *h = bytes(nt, 264);
    int n = h[6] | h[7] << 8;
    uint64_t sec = nt + 24 + (h[20] | h[21] << 8);
    reserve(0, rd32(h + 24 + 56));
    put(0, 0, rd32(h + 24 + 60));
    for (int i = 0; i < n; i++) {
        const uint8_t *s = bytes(sec + 40 * (uint64_t)i, 40);
        uint64_t size = rd32(s + 8), raw = rd32(s + 16);
        put(rd32(s + 12), rd32(s + 20), raw < size ? raw : size);
        if (!memcmp(s, ".text", 6)) code_start = rd32(s + 12), code_end = code_start + size;
    }
}
#else
static void load(void) {
    const uint8_t *h = bytes(0, 32);
    uint64_t end = 32 + (uint64_t)rd32(h + 20), hi = 0;
    bytes(0, end);
    for (int k = 0; k < 2; k++) {
        if (k) reserve(FIND_LOW, hi);
        for (uint64_t c = 32; c + 8 <= end && rd32(file + c + 4) >= 8; c += rd32(file + c + 4)) {
            const uint8_t *p = bytes(c, rd32(file + c + 4));
            if (rd32(p) != 0x19 || !memcmp(p + 8, "__PAGEZERO", 10)) continue;
            uint64_t va = rd64(p + 24), size = rd64(p + 32);
            if (!k && va + size > hi) hi = va + size;
            if (k) put(va, rd64(p + 40), rd64(p + 48));
            for (uint32_t i = 0; k && !memcmp(p + 8, "__TEXT", 7) && i < rd32(p + 64); i++)
                if (!memcmp(p + 72 + 80 * i, "__text", 7)) {
                    code_start = rd64(p + 72 + 80 * i + 32);
                    code_end = code_start + rd64(p + 72 + 80 * i + 40);
                }
        }
    }
}
#endif

int main(int argc, char **argv) {
    FILE *f = argc > 1 ? fopen(argv[1], "rb") : NULL;
    if (!f) die("find PROGRAM [--break SEED]");
    fseek(f, 0, SEEK_END);
    file_size = (size_t)ftell(f);
    file = mmap(NULL, file_size ? file_size : 1, PROT_READ, MAP_PRIVATE, fileno(f), 0);
    if (file == MAP_FAILED) die("can't read it");
    if (getenv("OTHER")) set = &SETS[1];
    load();
    munmap(file, file_size);
    struct rusage before, after;
    getrusage(RUSAGE_SELF, &before);
    long long t = oncord_now_ms();
    int ok = find_lists(argc > 2 ? 3000 : 60000);
    if (ok && argc > 3 && !strcmp(argv[2], "--break")) {
        srand((unsigned)atoi(argv[3]));
        uint8_t *list = (uint8_t *)(uintptr_t)
#if FIND_OS == 3
            fn_list;
        size_t each = 4;
#elif FIND_OS == 2
            fn_table;
        size_t each = 12;
#else
            fn_table;
        size_t each = 8;
#endif
        for (int i = 0; i < 20000; i++) list[(((size_t)rand() << 20) ^ (size_t)rand()) % (fn_count * each)] = (uint8_t)rand();
        for (int i = 0; i < 20000; i++)   // and in the code
            ((uint8_t *)IMG(code_start))[(((size_t)rand() << 20) ^ (size_t)rand()) % (code_end - code_start)] = (uint8_t)rand();
    }
    ok = ok && find_in_lists();
    t = oncord_now_ms() - t;
    getrusage(RUSAGE_SELF, &after);
    size_t np = 0, nt = 0;
    for (size_t i = 1; i < set->nprints; i++) np += set->print_at[i] != 0;
    for (size_t i = 1; i < set->nthings; i++) nt += set->thing_at[i] != 0;
    fprintf(stderr, "%s: %zu of %zu functions, %zu of %zu data, %lld ms\n", ok ? "searched" : "gave up", np,
        (size_t)set->nprints - 1, nt, (size_t)set->nthings - 1, t);
    unsigned long long old;
    while (scanf("%llx", &old) == 1) printf("%llx %llx\n", old, ok ? (unsigned long long)found_at((uintptr_t)old) : 0);
    return 0;
}
