// SPDX-License-Identifier: GPL-3.0-or-later

#include "native.addr.h"

#define OIA_NAME "OpenInApp"
#define OIA_MAX 2048

enum {
    OIA_SPOTIFY = 1,
    OIA_STEAM = 2,
    OIA_EPIC = 4,
    OIA_TIDAL = 8,
    OIA_ITUNES = 16
};

static struct timespec oia_seen = {-1, 0};
static int oia_apps = OIA_SPOTIFY | OIA_STEAM | OIA_EPIC | OIA_TIDAL | OIA_ITUNES;
static char oia_buf[OIA_MAX];

static int oia_lower_eq(const char *a, size_t n, const char *b) {
    if (strlen(b) != n) return 0;
    for (size_t i = 0; i < n; i++) {
        char c = a[i];
        if (c >= 'A' && c <= 'Z') c += 32;
        if (c != b[i]) return 0;
    }
    return 1;
}

// The n-th path segment of `path` (after the host), as pointer and length.
static int oia_segment(const char *path, size_t len, int n, const char **seg, size_t *slen) {
    size_t i = 0;
    for (int k = 0;; k++) {
        while (i < len && path[i] == '/') i++;
        if (i >= len || path[i] == '?' || path[i] == '#') return 0;
        size_t s = i;
        while (i < len && path[i] != '/' && path[i] != '?' && path[i] != '#') i++;
        if (k == n) {
            *seg = path + s;
            *slen = i - s;
            return 1;
        }
    }
}

static int oia_one_of(const char *s, size_t n, const char *const *words) {
    for (; *words; words++)
        if (oia_lower_eq(s, n, *words)) return 1;
    return 0;
}

// Whether a segment is a plain id or slug (letters, digits, '-', '_', '.').
static int oia_slug(const char *s, size_t n) {
    if (!n || n > 200) return 0;
    for (size_t i = 0; i < n; i++) {
        char c = s[i];
        if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '-' || c == '_' || c == '.'))
            return 0;
    }
    return 1;
}

static size_t oia_rewrite(const char *url, size_t n, int apps, char *out, size_t cap) {
    size_t skip = n >= 8 && oia_lower_eq(url, 8, "https://") ? 8 : n >= 7 && oia_lower_eq(url, 7, "http://") ? 7
                                                                                                             : 0;
    if (!skip || n >= cap) return 0;
    for (size_t i = 0; i < n; i++)              // only what a plain web link is made of
        if (url[i] <= ' ' || url[i] > '~' || url[i] == '"' || url[i] == '\\') return 0;
    // The host is everything up to the path. A port or a login stays in it, so
    // "store.steampowered.com:x@evil.example" is never taken for Steam's.
    const char *host = url + skip;
    size_t hlen = 0;
    while (skip + hlen < n && host[hlen] != '/' && host[hlen] != '?' && host[hlen] != '#') hlen++;
    const char *path = host + hlen, *a, *b;
    size_t plen = n - skip - hlen, al, bl;
    int r = 0;
    if (apps & OIA_SPOTIFY && oia_lower_eq(host, hlen, "open.spotify.com")) {
        static const char *const kinds[] = {"track", "album", "artist", "playlist", "user", "episode", "show", NULL};
        int k = oia_segment(path, plen, 0, &a, &al) && al > 5 && oia_lower_eq(a, 5, "intl-");   // a language prefix
        if (oia_segment(path, plen, k, &a, &al) && oia_one_of(a, al, kinds) && oia_segment(path, plen, k + 1, &b, &bl) && oia_slug(b, bl))
            r = snprintf(out, cap, "spotify:%.*s:%.*s", (int)al, a, (int)bl, b);
    } else if (apps & OIA_STEAM && (oia_lower_eq(host, hlen, "store.steampowered.com") || oia_lower_eq(host, hlen, "steamcommunity.com"))) {
        r = snprintf(out, cap, "steam://openurl/%.*s", (int)n, url);
    } else if (apps & OIA_EPIC && oia_lower_eq(host, hlen, "store.epicgames.com")) {
        for (int k = 0; k < 2 && !r; k++)   // /p/<slug>, or /<locale>/p/<slug>
            if (oia_segment(path, plen, k, &a, &al) && (oia_lower_eq(a, al, "p") || oia_lower_eq(a, al, "product")) &&
                oia_segment(path, plen, k + 1, &b, &bl) && oia_slug(b, bl))
                r = snprintf(out, cap, "com.epicgames.launcher://store/p/%.*s", (int)bl, b);
    } else if (apps & OIA_TIDAL && (oia_lower_eq(host, hlen, "tidal.com") || oia_lower_eq(host, hlen, "listen.tidal.com"))) {
        static const char *const kinds[] = {"track", "album", "artist", "playlist", "user", "video", "mix", NULL};
        int k = oia_segment(path, plen, 0, &a, &al) && oia_lower_eq(a, al, "browse");
        if (oia_segment(path, plen, k, &a, &al) && oia_one_of(a, al, kinds) && oia_segment(path, plen, k + 1, &b, &bl) && oia_slug(b, bl))
            r = snprintf(out, cap, "tidal://%.*s/%.*s", (int)al, a, (int)bl, b);
    } else if (apps & OIA_ITUNES && oia_lower_eq(host, hlen, "music.apple.com")) {
        r = snprintf(out, cap, "itunes://%.*s", (int)(n - skip), host);
    }
    return r > 0 && (size_t)r < cap ? (size_t)r : 0;
}

static int oia_read_bool(const char *key, int def) {
    FILE *f = fopen(state_path, "r");
    if (!f) return def;
    char want[64];
    int n = snprintf(want, sizeof want, "%%" OIA_NAME "\t%s\t", key);
    int v = def;
    char *line = NULL;
    size_t cap = 0;
    while (n > 0 && (size_t)n < sizeof want && getline(&line, &cap, f) > 0)
        if (!strncmp(line, want, (size_t)n)) {
            const char *t = strchr(line + n, '\t');
            if (t) v = t[1] != '0';
        }
    free(line);
    fclose(f);
    return v;
}

static void oia_settings(void) {
    if (oia_seen.tv_sec == state_mtime.tv_sec && oia_seen.tv_nsec == state_mtime.tv_nsec) return;
    oia_seen = state_mtime;
    static const char *const keys[] = {"spotify", "steam", "epic", "tidal", "itunes"};
    oia_apps = 0;
    for (int i = 0; i < 5; i++)
        if (oia_read_bool(keys[i], 1)) oia_apps |= 1 << i;
}

typedef void (*oia_hand_fn)(void *cx, const char *url, size_t len, uint64_t secs, uint64_t nanos);
static oia_hand_fn oia_orig;

static void oia_hook(void *cx, const char *url, size_t len, uint64_t secs, uint64_t nanos) {
    if (url && len && len < OIA_MAX && native_on(OIA_NAME)) {
        char in[OIA_MAX];
        size_t at = 0;
        for (; at < len; at += 256)   // mem_read takes a bounded amount at a time
            if (!mem_read(in + at, url + at, len - at < 256 ? len - at : 256)) break;
        if (at >= len) {
            oia_settings();
            size_t n = oia_rewrite(in, len, oia_apps, oia_buf, sizeof oia_buf);
            if (n) {
                LOG("OpenInApp: %.*s -> %.*s\n", (int)len, in, (int)n, oia_buf);
                oia_orig(cx, oia_buf, n, secs, nanos);
                return;
            }
        }
    }
    oia_orig(cx, url, len, secs, nanos);
}

static void oia_install(const struct native_build *b) {
    oia_orig = (oia_hand_fn)native_hook(b, OIA_HAND, (void *)oia_hook);
    LOG("OpenInApp: %s\n", oia_orig ? "hooked the OS link hand-off" : "couldn't hook");
    if (!oia_orig) fprintf(stderr, "[oncord] OpenInApp: couldn't hook the OS link hand-off, off\n");
}

NATIVE_PLUGIN(open_in_app, "OpenInApp", OIA_BUILDS, OIA_NFN, OIA_NDATA, oia_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&open_in_app)
