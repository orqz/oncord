// SPDX-License-Identifier: GPL-3.0-or-later
// AlwaysTrust: web links open without the "leaving Discord" question (domain), downloads without
// the suspicious-file warning (file). Patched at start; the
// blocked-domain and custom-protocol checks must stay as they are.

#include "../../preload/native/chat_rows.h"
#include "native.addr.h"

// Applies the build's patches [from, to), all or none. 0 on success.
static int at_apply(const struct native_build *b, size_t from, size_t to) {
    for (size_t i = from; i < to; i++)
        if (!native_patch_fits(&b->patch[i])) return -1;
    for (size_t i = from; i < to; i++)
        if (native_poke((uint8_t *)(base + b->patch[i].addr), b->patch[i].to, b->patch[i].nto)) {
            while (i-- > from) native_poke((uint8_t *)(base + b->patch[i].addr), b->patch[i].from, b->patch[i].nfrom);
            return -1;
        }
    return 0;
}

// Is this option on? Without the file: plugin.py's defaults, so downloads keep their warning.
static int at_opt(const char *key) {
    char v[8];
    const char *got = cr_read_opt("native-always-trust.txt", key, v, sizeof v);
    return got ? !strcmp(got, "1") : !strcmp(key, "domain");
}

static void at_install(const struct native_build *b) {
    if (!native_on("AlwaysTrust")) return;
    size_t n = 0;
    while (n < NATIVE_MAX_PATCHES && b->patch[n].addr) n++;
    int domain = at_opt("domain"), file = at_opt("file");
    if (domain && at_apply(b, 0, AT_NDOMAIN)) {
        fprintf(stderr, "[oncord] AlwaysTrust: couldn't patch the link check, links still ask\n");
        domain = 0;
    }
    if (file && at_apply(b, AT_NDOMAIN, n)) {
        fprintf(stderr, "[oncord] AlwaysTrust: couldn't patch the download check, it still warns\n");
        file = 0;
    }
    LOG("AlwaysTrust: %s, %s\n", domain ? "web links open directly" : "web links ask",
        file ? "no download warning" : "download warning kept");
}

NATIVE_PLUGIN(always_trust, "AlwaysTrust", AT_BUILDS, AT_NFN, AT_NDATA, at_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&always_trust)
