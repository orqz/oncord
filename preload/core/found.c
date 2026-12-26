// SPDX-License-Identifier: GPL-3.0-or-later
// A Phoenix without tables, right after a Discord update: takes FIND_BASE's with the addresses that
// find.c finds. Every byte that is written, the hooks' START and the struct offsets stay those of
// the tables.

static struct build found_build;
static int found_in_use;
static int found_few;

// Plugins that read nothing of Phoenix's but what their own functions and patches prove, so they
// are safe where its structs changed. One that calls Phoenix's shared functions isn't.
static const char *const ON_THEIR_OWN[] = {"AlwaysExpandRoles", "ColorSighted", "DisableCallIdle",
    "DontRoundMyTimestamps", "FavoriteEmojiFirst", "ImageLink", "MentionAvatars", "MutedServersActivityBadge",
    "NoMaskedUrlPaste", "NoReplyMention", "NoServerEmojis", "NoTypingAnimation", "OpenInApp", "PlainFolderIcon",
    "StickerPaste", "UnlockedAvatarZoom"};

static int on_its_own(const char *name) {
    for (size_t i = 0; i < sizeof ON_THEIR_OWN / sizeof *ON_THEIR_OWN; i++)
        if (!strcmp(ON_THEIR_OWN[i], name)) return 1;
    return 0;
}

#if defined(__APPLE__) && !defined(__aarch64__)
static const char *table_version(void) { return B->version; }
static int here(struct fn *f) { return f->addr != 0; }
static int patch_here(uintptr_t *addr, uint8_t *from, uint8_t *to, size_t n) { return *addr && from && to && n; }
static const struct build *build_found(void) { return NULL; }
static void use_set(int i) { (void)i; }
#else
#ifdef _WIN32
#define FIND_OS 2
#elif defined(__APPLE__)
#define FIND_OS 3
#else
#define FIND_OS 1
#endif

#ifdef _WIN32
struct mem_range {
    const void *p;
    size_t n;
};
extern int __attribute__((ms_abi)) PrefetchVirtualMemory(void *, size_t, const struct mem_range *, uint32_t);
#endif
static void read_ahead(const void *p, size_t n) {
#ifdef _WIN32
    PrefetchVirtualMemory((void *)-1 /* this process */, 1, &(struct mem_range){p, n}, 0);
#else
    const size_t most = 128 << 10;   // Linux reads no more than this for a call, whatever it's asked
    uintptr_t end = (uintptr_t)p + n;
    for (uintptr_t a = (uintptr_t)p & ~(uintptr_t)(sysconf(_SC_PAGESIZE) - 1); a < end; a += most)
        madvise((void *)a, end - a < most ? end - a : most, MADV_WILLNEED);
#endif
}
#include "find.c"
#include "kept.c"

#define FIND_MS 8000      // the longest the search may hold up Discord's start; find_later() goes on
#define MOST 80            // %: with fewer places Phoenix's structs can't be trusted to be the same
#define SOME 25            // with fewer it's another program altogether
#define TRIES 3           // starts in a row that ended early, until the found places aren't used any more
#define SURVIVED_S 15

static const char *table_version(void) { return found_in_use ? set->base : B->version; }
static void use_set(int i) { set = &SETS[i]; }

static int here(struct fn *f) {
    if (!found_in_use || !f->addr) return f->addr != 0;
    f->addr = found_at(f->addr);
    if (!f->addr || !in_code(f->addr)) return f->addr != 0;   // data keeps its hash: its bytes don't change
    if (f->len > code_end - f->addr) return f->addr = 0, 0;
    f->fnv = fnv1a((const uint8_t *)(base + f->addr), f->len);
    return 1;
}

static int patch_here(uintptr_t *addr, uint8_t *from, uint8_t *to, size_t n) {
    if (!found_in_use) return *addr != 0;
    uintptr_t old = *addr, a = *addr = found_at(old);
    if (!a || !in_code(a) || n > code_end - a) return 0;
    const uint8_t *now = (const uint8_t *)(base + a);
    for (size_t i = 1; i < set->nfixes; i++) {
        const struct fix *f = &set->fixes[i];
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

// A crash at every start would lock people out of Discord, so native-trying.txt counts the starts
// with found places until Discord has run with them for a while. Then it says 0: a second start
// while Discord runs ends at once, and that's no crash.

static char trying_path[512], trying_id[64];

static int trying_write(int n) {
    FILE *f = fopen(trying_path, "w");
    if (!f) return 0;
    fprintf(f, "%s%d\n", trying_id, n);
    int bad = ferror(f);
    return !(fclose(f) | bad);
}
#ifdef _WIN32
#define THREAD_TYPE uint32_t __attribute__((ms_abi))
extern void *__attribute__((ms_abi)) CreateThread(void *, size_t, THREAD_TYPE (*)(void *), void *, uint32_t, uint32_t *);
extern int __attribute__((ms_abi)) CloseHandle(void *);
extern void __attribute__((ms_abi)) Sleep(uint32_t);
#define sleep(s) Sleep((s) * 1000)
#else
#include <pthread.h>
#define THREAD_TYPE void *
#endif
static THREAD_TYPE thread_run(void *what) {
    ((void (*)(void))what)();
    return 0;
}
static int thread_start(void (*what)(void)) {
#ifdef _WIN32
    void *t = CreateThread(NULL, 0, thread_run, (void *)what, 0, NULL);
    if (t) CloseHandle(t);
    return t != NULL;
#else
    pthread_t t;
    return !pthread_create(&t, NULL, thread_run, (void *)what) && !pthread_detach(t);
#endif
}

static void trying_wait(void) {
    sleep(SURVIVED_S);
    trying_write(0);
}

static int trying(void) {
    char line[80] = {0};
    int n = 0;
    path_of(trying_path, sizeof trying_path, "native-trying.txt");
    snprintf(trying_id, sizeof trying_id, "%016llx %llx ", (unsigned long long)(FIND_ID ^ OTHER_ID), (unsigned long long)(code_end - code_start));
    FILE *f = fopen(trying_path, "r");
    if (f) {
        int same = fgets(line, sizeof line, f) && !strncmp(line, trying_id, strlen(trying_id));
        fclose(f);
        if (same) {
            n = atoi(line + strlen(trying_id));
            if (!n) return line[strlen(trying_id)] == '0';
        }
    }
    return n >= 0 && n < TRIES && trying_write(n + 1) && thread_start(trying_wait);
}

// oncord can do without these
static int may_miss(int i) {
    static const int some[] = {NAME_RENDER, NAME_VIEW, LOGIN_FORM, LOGIN_MSG, NODE_FULL, QR_COLUMN, INPUT_NEW, INPUT_RENDER,
        INPUT_NODE, REACTION_SLOT, PILL_CONTENTS, SYNC_THEMES, REFRESH, PAGE_SCROLL, PAINT_QUAD};
    static const int only_plugins[] = {CURRENT_VIEW, DIV_NEW, DIV_INTO_ANY, DIV_FLEX, DIV_FLEX_COL, CHILDREN_PUSH, ICON_RENDER};
    for (size_t k = 0; k < COUNT(some); k++)
        if (some[k] == i) return 1;
    for (size_t k = 0; k < COUNT(only_plugins) && set == &SETS[1]; k++)
        if (only_plugins[k] == i) return 1;
    return 0;
}

// Their list may have become shorter, so each is read with care.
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
// The code that was read counts as Discord's memory until it's given back.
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

static int places_here(int say) {
    int lost = 0, gone = 0;
    for (int i = 0; i < NALL; i++) {
        struct fn *f = &found_build.fn[i];
        if (!f->addr || here(f)) continue;
        if (say) fprintf(stderr, "%s%d", gone++ ? ", " : "[oncord] native: not in this Phoenix: function ", i);
        lost += !may_miss(i);
    }
    if (gone) fprintf(stderr, "\n");
    uintptr_t *some[] = {&found_build.div_location, &found_build.msg_vtable, &found_build.icon_list, &found_build.input_msg_vtable,
        &found_build.token_names, &found_build.themes};
    for (size_t k = 0; k < COUNT(some); k++) {
        int had = *some[k] != 0;
        *some[k] = found_at(*some[k]);
        lost += k < 2 && had && !*some[k];
    }
    if (!found_build.token_names || !tokens_fit(&found_build)) found_build.token_names = found_build.themes = found_build.ntokens = 0;
    return lost;
}

static void find_later(void) {
    long long began = oncord_now_ms();
    int all = 1;
    for (int i = 0; i < 2; i++) {
        use_set(i);
        all &= places_known(3600 * 1000);
    }
    use_set(0);
    if (all) kept_write();
#ifdef __linux__
    give_back();
#endif
    fprintf(stderr, "[oncord] native: %s (%d ms)\n", all ? "found the places for the next start" : "couldn't search this Phoenix",
        (int)(oncord_now_ms() - began));
}

static const struct build *build_found(void) {
    const struct build *from = NULL;
    for (size_t k = 0; k < NBUILDS; k++)
        if (!strcmp(BUILDS[k].version, FIND_BASE)) from = &BUILDS[k];
    if (!from) return NULL;
    long long began = oncord_now_ms();
    static char version[64];
    phoenix_version(version, sizeof version);
    kept_read();
    uint64_t had = places[1];
    int ok = places_known(FIND_MS), share = 0;
    if (ok) {
        found_build = *from;
        found_in_use = 1;
        share = found_share();
        found_few = places_here(1) || share < MOST;
    }
    if (ok && found_few) {
        struct fn alloc = found_build.fn[RUST_ALLOC];
        use_set(1);
        found_build = OTHER.build;
        if (places_known(FIND_MS) && !places_here(0) && found_share() >= MOST) layout = &OTHER.layout;
        else {   // __rust_alloc has no structs
            use_set(0);
            found_build = (struct build){0};
            found_build.fn[RUST_ALLOC] = alloc;
        }
    }
    found_build.version = version;
    if (!ok) {
        fit_again = oncord_now_ms() > find_until && thread_start(find_later);
        fprintf(stderr, "[oncord] native: couldn't search this Phoenix (%d ms)%s\n", (int)(oncord_now_ms() - began),
            fit_again ? ", going on in the background" : "");
        return NULL;
    }
    if (places[1] != had) kept_write();
#ifdef __linux__
    give_back();
#endif
    int use = (share >= SOME || layout != &USUAL) && trying();
    fprintf(stderr, "[oncord] native: a new Phoenix, found %d %% of the places in %d ms%s\n", share, (int)(oncord_now_ms() - began),
        share < SOME && layout == &USUAL ? ", too few"
            : !use                       ? ", not used: Discord didn't stay open with them the last times"
            : layout != &USUAL           ? ", so oncord's pages and only a few plugins run"
            : found_few                  ? ", so only a few plugins run"
                                         : "");
    if (use) return &found_build;
    found_in_use = found_few = 0;
    layout = &USUAL;
    return NULL;
}
#endif
