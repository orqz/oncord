// SPDX-License-Identifier: GPL-3.0-or-later

static void text(void *out, const char *s) {
    struct {
        const char *p;
        size_t n;
        size_t one, zero;
    } fallback = {s, strlen(s), 1, 0};
#ifdef __APPLE__   // arm64: a big result goes where x8 says, which is what C does for a returned struct
    typedef struct {
        uint8_t b[24];
    } shared_string;
    *(shared_string *)out = ((shared_string (*)(const char *, size_t, uint64_t, const void *))at(TRANSLATE))(
        "ONCORD", 6, 0x6f6e636f72640001ull, &fallback);
#else
    ((translate_fn)at(TRANSLATE))(out, "ONCORD", 6, 0x6f6e636f72640001ull, &fallback);
#endif
}

struct rstr {
    const char *p;
    size_t n;
};
static struct rstr intern(const char *s, size_t n) {
    static struct rstr *set;
    static size_t cap, used;
    if ((used + 1) * 2 > cap) {
        size_t ncap = cap ? cap * 2 : 1024;
        struct rstr *t = calloc(ncap, sizeof *t);
        if (!t) return (struct rstr){"", 0};
        for (size_t i = 0; i < cap; i++) {
            if (!set[i].p) continue;
            size_t j = fnv1a((const uint8_t *)set[i].p, set[i].n) & (ncap - 1);
            while (t[j].p) j = (j + 1) & (ncap - 1);
            t[j] = set[i];
        }
        free(set);
        set = t;
        cap = ncap;
    }
    size_t i = fnv1a((const uint8_t *)s, n) & (cap - 1);
    for (; set[i].p; i = (i + 1) & (cap - 1))
        if (set[i].n == n && !memcmp(set[i].p, s, n)) return set[i];
    char *c = malloc(n + 1);
    if (!c) return (struct rstr){"", 0};
    memcpy(c, s, n);
    c[n] = 0;
    set[i] = (struct rstr){c, n};
    used++;
    return set[i];
}

static const char *ui_str(const char *s) { return intern(s, strlen(s)).p; }
static const char *kept(const char *s) { return ui_str(s); }   // the older name, still used by plugins

static size_t smol_get(const uint8_t *s, const char **p) {
    if (s[0] < 24) {
        *p = (const char *)s + 1;
        return s[0];
    }
    const char *q = *(const char *const *)(s + 8);
    *p = s[0] == 24 ? q : q + 16;
    return *(const size_t *)(s + 16);
}

static void smol_static(uint8_t *s, struct rstr t) {
    memset(s, 0, 24);
    s[0] = 24;
    memcpy(s + 8, &t.p, 8);
    memcpy(s + 16, &t.n, 8);
}
