// SPDX-License-Identifier: GPL-3.0-or-later
// A Phoenix that oncord has no tables for, right after a Discord update: makes them from the ones of FIND_BASE and the
// addresses that find.c finds. What isn't found stays off. Only addresses change: every byte that is written, the hooks'
// START and the struct offsets are still those of the tables.

static struct build found_build;
static int found_in_use;   // B is found_build

#if defined(__APPLE__) && !defined(__aarch64__)   // Intel Macs: nothing native is ported
static const char *table_version(void) { return B->version; }
static int here(struct fn *f) { return f->addr != 0; }
static int patch_here(uintptr_t *addr, uint8_t *from, uint8_t *to, size_t n) { return *addr && from && to && n; }
static const struct build *build_found(void) { return NULL; }
#else
#ifdef _WIN32
#define FIND_OS 2
#elif defined(__APPLE__)
#define FIND_OS 3
#else
#define FIND_OS 1
#endif
#include "find.c"

#define FIND_MS 3000      // the longest the search may hold up Discord's start. It takes 0.05 s, or as long as the disk
                          // needs for the code (300 MB). What was read stays in memory, so the next start gets further.
#define TRIES 3           // starts in a row that ended early: then the found places aren't used any more
#define SURVIVED_S 15

// The tables' entry that goes with B
static const char *table_version(void) { return found_in_use ? FIND_BASE : B->version; }

// Moves a table's row to where it is in this program. 0 if it isn't there.
static int here(struct fn *f) {
    if (!found_in_use || !f->addr) return f->addr != 0;
    f->addr = found_at(f->addr);
    if (!f->addr || !in_code(f->addr)) return f->addr != 0;   // data keeps its hash: its bytes don't change
    if (f->len > code_end - f->addr) return f->addr = 0, 0;
    f->fnv = fnv1a((const uint8_t *)(base + f->addr), f->len);   // the whole function was compared already
    return 1;
}

// The same for a patch: its place, and the addresses inside its bytes.
static int patch_here(uintptr_t *addr, uint8_t *from, uint8_t *to, size_t n) {
    if (!found_in_use) return *addr != 0;
    uintptr_t old = *addr, a = *addr = found_at(old);
    if (!a || !in_code(a) || n > code_end - a) return 0;
    const uint8_t *now = (const uint8_t *)(base + a);
    for (size_t i = 1; i < COUNT(FIXES); i++) {
        const struct fix *f = &FIXES[i];
        if (f->at + FIND_LOW != old) continue;
        if (f->off + 4u > n) return 0;
        memcpy(from + f->off, now + f->off, 4);
        if (f->to) {
            uintptr_t there = found_at((uintptr_t)(f->to + FIND_LOW));
            int64_t far = (int64_t)there - (int64_t)(a + f->off + f->more);
            int32_t rel = (int32_t)far;
            if (!there || rel != far) return 0;
            memcpy(to + f->off, &rel, 4);
        } else memcpy(to + f->off, now + f->off, 4);
    }
    return !memcmp(now, from, n);
}

// A crash at every start would lock people out of Discord. So native-trying.txt counts the starts with found places
// until Discord has run with them for a while. From then on it says 0 and nothing is counted: a second start while
// Discord runs ends at once, and that's no crash.

static char trying_path[512], trying_id[64];

static int trying_write(int n) {
    FILE *f = fopen(trying_path, "w");
    if (!f) return 0;
    fprintf(f, "%s%d\n", trying_id, n);
    int bad = ferror(f);
    return !(fclose(f) | bad);
}
static void trying_done(void) { trying_write(0); }
#ifdef _WIN32
extern void *__attribute__((ms_abi)) CreateThread(void *, size_t, uint32_t(__attribute__((ms_abi)) *)(void *), void *, uint32_t, uint32_t *);
extern int __attribute__((ms_abi)) CloseHandle(void *);
extern void __attribute__((ms_abi)) Sleep(uint32_t);
static uint32_t __attribute__((ms_abi)) trying_wait(void *unused) {
    (void)unused;
    Sleep(SURVIVED_S * 1000);
    trying_done();
    return 0;
}
static int trying_watch(void) {
    void *t = CreateThread(NULL, 0, trying_wait, NULL, 0, NULL);
    if (t) CloseHandle(t);
    return t != NULL;
}
#else
#include <pthread.h>
static void *trying_wait(void *unused) {
    (void)unused;
    sleep(SURVIVED_S);
    trying_done();
    return NULL;
}
static int trying_watch(void) {
    pthread_t t;
    if (pthread_create(&t, NULL, trying_wait, NULL)) return 0;
    pthread_detach(t);
    return 1;
}
#endif

// Counts this start. 0: too many ended early, or it can't be counted.
static int trying(void) {
    char line[80] = {0};
    int n = 0;
    path_of(trying_path, sizeof trying_path, "native-trying.txt");
    snprintf(trying_id, sizeof trying_id, "%016llx %llx ", (unsigned long long)FIND_ID, (unsigned long long)(code_end - code_start));
    FILE *f = fopen(trying_path, "r");
    if (f) {
        int same = fgets(line, sizeof line, f) && !strncmp(line, trying_id, strlen(trying_id));
        fclose(f);
        if (same) {
            n = atoi(line + strlen(trying_id));
            if (!n) return line[strlen(trying_id)] == '0';
        }
    }
    return n >= 0 && n < TRIES && trying_write(n + 1) && trying_watch();
}

// Without these some part of oncord does without. All others have to be there.
static int may_miss(int i) {
    static const int some[] = {NAME_RENDER, NAME_VIEW, LOGIN_FORM, LOGIN_MSG, NODE_FULL, QR_COLUMN, INPUT_NEW, INPUT_RENDER,
        INPUT_NODE, REACTION_SLOT, PILL_CONTENTS, SYNC_THEMES, REFRESH, PAGE_SCROLL, PAINT_QUAD};
    for (size_t k = 0; k < COUNT(some); k++)
        if (some[k] == i) return 1;
    return 0;
}

// Are the colour tokens' names the ones oncord knows? Their list may have become shorter, so each is read with care.
static int tokens_fit(const struct build *b) {
    uint64_t h = 0xcbf29ce484222325ull;
    for (uint32_t i = 0; i < b->ntokens; i++) {
        uint64_t s[2];
        char name[200];
        if (!mem_read(s, (const void *)(base + b->token_names + 16 * (uintptr_t)i), 16) || s[1] >= sizeof name ||
            !mem_read(name, (const void *)(uintptr_t)s[0], s[1])) return 0;
        name[s[1]] = '\n';
        h = hash_more(h, (const uint8_t *)name, s[1] + 1);
    }
    return h == b->tokens_fnv;
}

#ifdef __linux__
// The code that was read counts as Discord's memory until it's given back. Not if somebody has written into it.
static void give_back(void) {
    long page = sysconf(_SC_PAGESIZE);
    uintptr_t lo = (base + code_start + page - 1) & ~(uintptr_t)(page - 1), hi = (base + code_end) & ~(uintptr_t)(page - 1);
    unsigned long long from, to, kb;
    int in = 0, clean = 0;
    char line[512];
    FILE *f = fopen("/proc/self/smaps", "r");
    while (f && !clean && fgets(line, sizeof line, f)) {
        if (sscanf(line, "%llx-%llx ", &from, &to) == 2) in = from <= lo && to >= hi;
        else if (in && sscanf(line, "Anonymous: %llu kB", &kb) == 1) {
            if (kb) break;
            clean = 1;
        }
    }
    if (f) fclose(f);
    if (clean) madvise((void *)lo, hi - lo, MADV_DONTNEED);
}
#endif

// The tables for this program, or NULL. Before any hook.
static const struct build *build_found(void) {
    const struct build *from = NULL;
    for (size_t k = 0; k < NBUILDS; k++)
        if (!strcmp(BUILDS[k].version, FIND_BASE)) from = &BUILDS[k];
    if (!from) return NULL;
    long long began = oncord_now_ms();
    int ok = find_all(FIND_MS);
#ifdef __linux__
    give_back();
#endif
    if (!ok) {
        fprintf(stderr, "[oncord] native: couldn't search this Phoenix (%d ms)\n", (int)(oncord_now_ms() - began));
        return NULL;
    }
    static char version[64];
    phoenix_version(version, sizeof version);
    found_build = *from;
    found_build.version = version;
    found_in_use = 1;
    int lost = 0;
    for (int i = 0; i < NALL; i++) {
        struct fn *f = &found_build.fn[i];
        if (!f->addr || here(f)) continue;
        fprintf(stderr, "[oncord] native: function %d isn't in this Phoenix\n", i);
        lost += !may_miss(i);
    }
    uintptr_t *some[] = {&found_build.div_location, &found_build.msg_vtable, &found_build.icon_list, &found_build.input_msg_vtable,
        &found_build.token_names, &found_build.themes};
    for (size_t k = 0; k < COUNT(some); k++) {
        int had = *some[k] != 0;
        *some[k] = found_at(*some[k]);
        lost += k < 2 && had && !*some[k];
    }
    if (!found_build.token_names || !tokens_fit(&found_build)) found_build.token_names = found_build.themes = found_build.ntokens = 0;
    const char *why = lost ? "too much of it changed" : !trying() ? "Discord didn't stay open with them the last times"
                                                                  : NULL;
    fprintf(stderr, "[oncord] native: a new Phoenix, searched it in %d ms%s%s\n", (int)(oncord_now_ms() - began),
        why ? ", not used: " : "", why ? why : "");
    if (!why) return &found_build;
    found_in_use = 0;
    return NULL;
}
#endif
