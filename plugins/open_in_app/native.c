// SPDX-License-Identifier: GPL-3.0-or-later
// Links to Spotify, Steam, the Epic store, Tidal and Apple Music open in their desktop apps.

// The hook sits on Phoenix's OS hand-off, which every link reaches after Phoenix's checks. So the
// blocked-domain check and the leaving-Discord question see the web link, and the refusal of
// dangerous schemes sees the app link.

#include "native.addr.h"
#include "../../preload/native/links.h"

#define OIA_NAME "OpenInApp"

enum {
    OIA_SPOTIFY = 1,
    OIA_STEAM = 2,
    OIA_EPIC = 4,
    OIA_TIDAL = 8,
    OIA_ITUNES = 16
};

static int oia_lower_eq(const char *a, size_t n, const char *b) {
    if (strlen(b) != n) return 0;
    for (size_t i = 0; i < n; i++) {
        char c = a[i];
        if (c >= 'A' && c <= 'Z') c += 32;
        if (c != b[i]) return 0;
    }
    return 1;
}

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
    size_t skip = lk_scheme(url, n);
    if (!skip || n >= cap) return 0;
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
        int k = oia_segment(path, plen, 0, &a, &al) && al > 5 && oia_lower_eq(a, 5, "intl-");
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

static int oia_apps(void) {
    static const char *const keys[] = {"spotify", "steam", "epic", "tidal", "itunes"};
    int apps = 0;
    for (int i = 0; i < 5; i++)
        if (native_setting_on(OIA_NAME, keys[i], 1)) apps |= 1 << i;
    return apps;
}

static size_t oia_link(const char *url, size_t len, char *out, size_t cap) {
    size_t n = native_on(OIA_NAME) ? oia_rewrite(url, len, oia_apps(), out, cap) : 0;
    if (n) LOG("OpenInApp: %.*s -> %.*s\n", (int)len, url, (int)n, out);
    return n;
}

static void oia_install(const struct native_build *b) {
    int failed = lk_listen(b, OIA_HAND, oia_link);
    LOG("OpenInApp: %s\n", failed ? "couldn't hook" : "hooked the OS link hand-off");
    if (failed) fprintf(stderr, "[oncord] OpenInApp: couldn't hook the OS link hand-off, off\n");
}

NATIVE_PLUGIN(open_in_app, "OpenInApp", OIA_BUILDS, OIA_NFN, OIA_NDATA, oia_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&open_in_app)
