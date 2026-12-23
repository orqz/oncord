// SPDX-License-Identifier: GPL-3.0-or-later
// What several of Phoenix's threads use, without locks: thread variables, and texts kept for good.

// THREAD_VAR(int, depth): `*depth()` is this thread's own int, 0 at first.
#ifdef ONCORD_NATIVE_LIBC_H   // Windows: __thread needs a C runtime, which oncord.dll has none of
#define THREAD_VAR(type, name) \
    static type *name(void) { \
        static unsigned long slot; \
        static type shared; \
        return oncord_thread_var(&slot, sizeof(type), &shared); \
    }
#else
#define THREAD_VAR(type, name) \
    static type *name(void) { \
        static __thread type own; \
        return &own; \
    }
#endif

struct rstr {
    const char *p;
    size_t n;
};

// Phoenix may keep a &'static str (element tree, image cache keys) for any time, so each text is
// stored once and never freed. Any thread.
#define KEEP_BUCKETS 32768   // a power of two
struct keep_node {
    struct keep_node *next;
    size_t n;
    char text[];
};
static struct keep_node *keep_buckets[KEEP_BUCKETS];

static struct rstr intern(const char *s, size_t n) {
    struct keep_node **bucket = &keep_buckets[fnv1a((const uint8_t *)s, n) & (KEEP_BUCKETS - 1)];
    struct keep_node *first = __atomic_load_n(bucket, __ATOMIC_ACQUIRE), *seen = NULL, *mine = NULL;
    for (;;) {
        for (struct keep_node *k = first; k != seen; k = k->next)
            if (k->n == n && !memcmp(k->text, s, n)) {
                free(mine);   // another thread was first
                return (struct rstr){k->text, n};
            }
        seen = first;
        if (!mine) {
            mine = malloc(sizeof *mine + n + 1);
            if (!mine) return (struct rstr){"", 0};
            mine->n = n;
            memcpy(mine->text, s, n);
            mine->text[n] = 0;
        }
        mine->next = first;
        if (__atomic_compare_exchange_n(bucket, &first, mine, 0, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE))
            return (struct rstr){mine->text, n};
    }
}

static const char *keep(const char *s) { return intern(s, strlen(s)).p; }
