// SPDX-License-Identifier: GPL-3.0-or-later

#ifndef NF_RECHECK_MS
#define NF_RECHECK_MS 1
#endif
#ifdef ONCORD_NATIVE_LIBC_H
#define nf_now_ms oncord_now_ms   // Windows: GetTickCount64
#else
static long long nf_now_ms(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (long long)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}
#endif
#define NF_MAX_FILES 48
static struct {
    const char *path;
    long long at;
    int gone;
} nf_seen[NF_MAX_FILES];

static FILE *nf_reopen(const char *path, struct timespec *mtime, int *missing) {
    struct stat st;
    *missing = stat(path, &st) != 0;
    if (*missing) return NULL;
    if (st.st_mtim.tv_sec == mtime->tv_sec && st.st_mtim.tv_nsec == mtime->tv_nsec) return NULL;
    FILE *f = fopen(path, "r");
    if (f) *mtime = st.st_mtim;
    return f;
}

static FILE *nf_changed(const char *path, struct timespec *mtime, int *gone) {
    size_t k = sizeof nf_seen / sizeof *nf_seen;
    if (NF_RECHECK_MS) {
        long long now = nf_now_ms();
        k = 0;
        while (k < sizeof nf_seen / sizeof *nf_seen && nf_seen[k].path && nf_seen[k].path != path) k++;
        if (k < sizeof nf_seen / sizeof *nf_seen) {
            if (nf_seen[k].path && now - nf_seen[k].at < NF_RECHECK_MS) {
                if (gone) *gone = nf_seen[k].gone;
                return NULL;
            }
            nf_seen[k].path = path;
            nf_seen[k].at = now;
        }
    }
    int missing;
    FILE *f = nf_reopen(path, mtime, &missing);
    if (k < sizeof nf_seen / sizeof *nf_seen) nf_seen[k].gone = missing;
    if (gone) *gone = missing;
    return f;
}

// How many lines f has (to size a table); rewinds it.
static size_t nf_lines(FILE *f) {
    size_t lines = 0;
    int c;
    while ((c = fgetc(f)) != EOF) lines += c == '\n';
    rewind(f);
    return lines;
}

static size_t nf_slots(size_t lines) {
    size_t slots = 64;
    while (slots < lines * 2) slots *= 2;
    return slots;
}

// Where an id's search starts in such a table (Fibonacci hashing).
#define NF_HASH(id) ((uint64_t)(id) * 0x9e3779b97f4a7c15ull)
