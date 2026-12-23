// SPDX-License-Identifier: GPL-3.0-or-later
// Text handed to Phoenix: SharedStrings (text()), kept strings, and Phoenix's small strings

// A SharedString: the translator doesn't know the key, so it hands back our fallback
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

// Drops a last character that snprintf cut in the middle: Phoenix takes our texts as valid UTF-8.
static char *whole_chars(char *s) {
    size_t n = strlen(s), k = n;
    while (k && ((uint8_t)s[k - 1] & 0xc0) == 0x80) k--;
    uint8_t c = k ? (uint8_t)s[k - 1] : 0;
    size_t want = c >= 0xf0 ? 4 : c >= 0xe0 ? 3
        : c >= 0xc0                         ? 2
                                            : 1;
    if (k && n - (k - 1) < want) s[k - 1] = 0;
    return s;
}

// Text we make for the page, never freed: Phoenix keeps the pointer and may paint it frames later.
static const char *ui_str(const char *s) { return keep(s); }
static const char *kept(const char *s) { return keep(s); }   // the older name, still used by plugins

// Phoenix's small strings (24 bytes). First byte below 24: inline, that's its length; 24: a
// &'static str (ptr, len at +8, +16); 25: an Arc<str> (ptr to its two counts, then the text). Only
// 25 is ever freed.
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
