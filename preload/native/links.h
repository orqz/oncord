// SPDX-License-Identifier: GPL-3.0-or-later
// Links on their way to the OS. The function that every link reaches after Phoenix's checks is
// hooked once: OpenInApp's native.addr.h says which.
#ifndef ONCORD_LINKS_H
#define ONCORD_LINKS_H

#define LK_MAX 2048
#define LK_TAKEN ((size_t)-1)

// 0: leave the link alone. LK_TAKEN: the plugin does something else with it. Otherwise the length
// of the link in out, which opens instead.
typedef size_t (*lk_fn)(const char *url, size_t len, char *out, size_t cap);
static lk_fn lk_fns[4];

// fn(cx, url ptr, len, seconds, nanoseconds): the last two are the click's Instant, handed on as
// they came
typedef void (*lk_hand_fn)(void *cx, const char *url, size_t len, uint64_t secs, uint64_t nanos);
static lk_hand_fn lk_orig;

static void lk_hook(void *cx, const char *url, size_t len, uint64_t secs, uint64_t nanos) {
    static char in[LK_MAX], out[LK_MAX];
    int read = url && len && len < LK_MAX;
    for (size_t at = 0; read && at < len; at += 256)
        read = mem_read(in + at, url + at, len - at < 256 ? len - at : 256);
    for (size_t i = 0; read && i < sizeof lk_fns / sizeof *lk_fns && lk_fns[i]; i++) {
        size_t n = lk_fns[i](in, len, out, sizeof out);
        if (n == LK_TAKEN) return;
        if (!n) continue;
        lk_orig(cx, out, n, secs, nanos);
        return;
    }
    lk_orig(cx, url, len, secs, nanos);
}

// i: the plugin's row of the hand-off. 0 when fn gets the links.
static int lk_listen(const struct native_build *b, int i, lk_fn fn) {
    size_t n = 0;
    while (n < sizeof lk_fns / sizeof *lk_fns && lk_fns[n]) n++;
    if (n == sizeof lk_fns / sizeof *lk_fns) return -1;
    if (!lk_orig) lk_orig = (lk_hand_fn)native_hook(b, i, (void *)lk_hook);
    if (!lk_orig) return -1;
    lk_fns[n] = fn;
    return 0;
}

// with: in small letters
static int lk_starts(const char *s, size_t n, const char *with) {
    size_t i = 0;
    for (; with[i] && i < n; i++)
        if ((s[i] >= 'A' && s[i] <= 'Z' ? s[i] + 32 : s[i]) != with[i]) return 0;
    return !with[i];
}

static size_t lk_scheme(const char *url, size_t n) {
    for (size_t i = 0; i < n; i++)
        if (url[i] <= ' ' || url[i] > '~' || url[i] == '"' || url[i] == '\\') return 0;
    if (lk_starts(url, n, "https://")) return 8;
    return lk_starts(url, n, "http://") ? 7 : 0;
}

#endif
