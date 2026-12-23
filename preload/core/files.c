// SPDX-License-Identifier: GPL-3.0-or-later
// Reads the proxy's small text files (native-*.txt), again when their modification time changes.
// nf_changed is for files only the UI thread asks for, struct nf_file for any thread.

// Stat a file at most this often: a frame asks for every name, reply and pill. 0: every time.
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
// When each file was last looked at, keyed by its path buffer (which never moves). Files past the
// limit are looked at every time; tests/test_native_table_limits.py counts them.
#define NF_MAX_FILES 16
static struct {
    const char *path;
    long long at;
    int gone;
} nf_seen[NF_MAX_FILES];

// Opens path if its time isn't *mtime any more, and updates *mtime. *missing: the file isn't
// there. Any thread.
static FILE *nf_reopen(const char *path, struct timespec *mtime, int *missing) {
    struct stat st;
    *missing = stat(path, &st) != 0;
    if (*missing) return NULL;
    if (st.st_mtim.tv_sec == mtime->tv_sec && st.st_mtim.tv_nsec == mtime->tv_nsec) return NULL;
    FILE *f = fopen(path, "r");
    if (f) *mtime = st.st_mtim;
    return f;
}

// nf_reopen for the UI thread, at most every NF_RECHECK_MS. NULL: nothing new to read.
// *gone (may be NULL): the file wasn't there at the last look.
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

// Slots for an open-addressing table of that many ids: a power of two, at most half full
static size_t nf_slots(size_t lines) {
    size_t slots = 64;
    while (slots < lines * 2) slots *= 2;
    return slots;
}

// Where an id's search starts in such a table (Fibonacci hashing).
#define NF_HASH(id) ((uint64_t)(id) * 0x9e3779b97f4a7c15ull)

// Files that any thread may ask for. What one says is a block that never changes once published.
// A thread that finds a newer file parses it itself, and the first to finish publishes.

// The start of each block.
struct nf_data {
    struct nf_data *next;       // among the replaced ones
    struct timespec mtime;      // the file's, when it was read
    unsigned pins;              // nf_pin; NF_DROPPED: the last nf_unpin frees it
};
#define NF_DROPPED 0x80000000u
struct nf_file {
    const char *path;
    struct nf_data *(*parse)(FILE *f, const struct nf_data *was);   // one malloc'd block, or NULL
    int keep;                   // 1: a file that goes missing leaves the last block, 0: none
    struct nf_data *cur;
    long long next_look;        // nf_now_ms()
};

// A block is read between nf_enter and nf_leave. A replaced one is freed once no thread is between
// those: whoever comes later can only find the new one.
static size_t nf_readers;
static struct nf_data *nf_replaced;

static void nf_enter(void) { __atomic_add_fetch(&nf_readers, 1, __ATOMIC_SEQ_CST); }

static void nf_retire(struct nf_data *d) {
    d->next = __atomic_load_n(&nf_replaced, __ATOMIC_RELAXED);
    while (!__atomic_compare_exchange_n(&nf_replaced, &d->next, d, 0, __ATOMIC_SEQ_CST, __ATOMIC_RELAXED)) {}
}

static void nf_leave(void) {
    if (__atomic_sub_fetch(&nf_readers, 1, __ATOMIC_SEQ_CST) || !__atomic_load_n(&nf_replaced, __ATOMIC_RELAXED)) return;
    // take the list first, then look again: only what was replaced before this look may go
    struct nf_data *d = __atomic_exchange_n(&nf_replaced, NULL, __ATOMIC_SEQ_CST), *next;
    int busy = __atomic_load_n(&nf_readers, __ATOMIC_SEQ_CST) != 0;
    for (; d; d = next) {
        next = d->next;
        if (busy) nf_retire(d);
        else if (!__atomic_fetch_or(&d->pins, NF_DROPPED, __ATOMIC_ACQ_REL)) free(d);
    }
}

// Keeps a block past nf_leave (call it before that), until nf_unpin.
static void nf_pin(const struct nf_data *d) { __atomic_add_fetch(&((struct nf_data *)d)->pins, 1, __ATOMIC_RELAXED); }
static void nf_unpin(const struct nf_data *d) {
    if (__atomic_fetch_sub(&((struct nf_data *)d)->pins, 1, __ATOMIC_ACQ_REL) == (NF_DROPPED | 1)) free((void *)d);
}

// The file's newest block, or NULL without one. Between nf_enter and nf_leave.
static const struct nf_data *nf_get(struct nf_file *file) {
    long long now = nf_now_ms();
    if (NF_RECHECK_MS && now < __atomic_load_n(&file->next_look, __ATOMIC_RELAXED))
        return __atomic_load_n(&file->cur, __ATOMIC_SEQ_CST);
    for (int tries = 0; tries < 3; tries++) {   // again if another thread published: its file may be the older one
        struct nf_data *was = __atomic_load_n(&file->cur, __ATOMIC_SEQ_CST), *new = NULL;
        struct timespec mtime = was ? was->mtime : (struct timespec){0, 0};
        int missing;
        FILE *f = nf_reopen(file->path, &mtime, &missing);
        if (missing ? !was || file->keep : !f) break;
        if (f) {
            new = file->parse(f, was);
            fclose(f);
            if (!new) break;
            new->mtime = mtime;
        }
        if (__atomic_compare_exchange_n(&file->cur, &was, new, 0, __ATOMIC_SEQ_CST, __ATOMIC_SEQ_CST)) {
            if (was) nf_retire(was);
            break;
        }
        free(new);
    }
    // only now: until the new block is there, other threads look for themselves
    __atomic_store_n(&file->next_look, now + NF_RECHECK_MS, __ATOMIC_RELAXED);
    return __atomic_load_n(&file->cur, __ATOMIC_SEQ_CST);
}
