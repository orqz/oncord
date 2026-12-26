// SPDX-License-Identifier: GPL-3.0-or-later
// Typing ':' in the message box suggests only standard emojis, or also the current server's
// (native-server-emojis.txt).

// One collect call takes the matches from a vec::IntoIter. The hook sorts that buffer, Unicode
// matches in front, and moves the iterator's end back to the last of them. The custom ones are then
// never dropped: their few bytes are leaked rather than risk a double free.

#include "../../preload/native/chat_rows.h"
#include "native.addr.h"

struct nse_iter {
    uint8_t *buf, *ptr;
    size_t cap;
    uint8_t *end;
};
typedef void *(*nse_collect_fn)(void *out, struct nse_iter *it);
static nse_collect_fn nse_orig;

static struct cr_table *nse_table;

static int nse_is_from(const uint8_t *match, const char *server) {
    size_t len = *(const size_t *)(match + NSE_SERVER + 0x10);
    return server && *server && len == strlen(server) && !memcmp(*(const char *const *)(match + NSE_SERVER + 8), server, len);
}

// Keeps the Unicode matches (first word 0) and those of `server` in order; returns how many were
// dropped.
static size_t nse_filter(struct nse_iter *it, const char *server) {
    if (!it || !it->ptr || it->end < it->ptr || (size_t)(it->end - it->ptr) % NSE_STRIDE) return 0;
    uint8_t tmp[NSE_STRIDE];
    uint8_t *keep = it->ptr;
    for (uint8_t *m = it->ptr; m < it->end; m += NSE_STRIDE) {
        if (*(uint64_t *)m != 0 && !nse_is_from(m, server)) continue;
        if (m != keep) {                      // swap: no match may be lost or doubled
            memcpy(tmp, keep, NSE_STRIDE);
            memcpy(keep, m, NSE_STRIDE);
            memcpy(m, tmp, NSE_STRIDE);
        }
        keep += NSE_STRIDE;
    }
    size_t gone = (size_t)(it->end - keep) / NSE_STRIDE;
    it->end = keep;
    return gone;
}

static void *nse_collect(void *out, struct nse_iter *it) {
    const char *shown = native_on("NoServerEmojis") ? native_setting("NoServerEmojis", "shownEmojis", NULL) : "all";
    if (!shown || strcmp(shown, "all")) {
        int here = shown && !strcmp(shown, "currentServer");
        if (here) cr_reload(nse_table);
        nse_filter(it, here ? cr_opt(nse_table, "server") : NULL);
    }
    return CALL_OUT(nse_orig, out, it);
}

#if NATIVE_MAC
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_nse_collect_thunk\n"
    "_oncord_nse_collect_thunk:\n"           // collect(out: x8, iter: x0)
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_nse_collect\n");
void oncord_nse_collect_thunk(void);
__attribute__((used, visibility("hidden"))) void *oncord_nse_collect(void *out, struct nse_iter *it) {
    return nse_collect(out, it);
}
#define NSE_DETOUR ((void *)oncord_nse_collect_thunk)
#else
#define NSE_DETOUR ((void *)nse_collect)
#endif

static void nse_install(const struct native_build *b) {
    nse_table = cr_table("native-server-emojis.txt");
    nse_orig = (nse_collect_fn)native_hook(b, NSE_COLLECT, NSE_DETOUR);
    LOG("NoServerEmojis: %s\n", nse_orig ? "hooked" : "couldn't hook");
}

NATIVE_PLUGIN(no_server_emojis, "NoServerEmojis", NSE_BUILDS, NSE_NFN, NSE_NDATA, nse_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&no_server_emojis)
