// SPDX-License-Identifier: GPL-3.0-or-later
// NoPendingCount: no count or dot for incoming friend requests. Patched at start. Message requests keep theirs: Phoenix also uses it to decide
// whether that row shows.

#include "native.addr.h"

static void np_install(const struct native_build *b) {
    if (!native_on("NoPendingCount")) return;
    if (native_patch_all(b)) {
        fprintf(stderr, "[oncord] NoPendingCount: couldn't patch the friend request counts, off\n");
        return;
    }
    LOG("NoPendingCount: friend request counts hidden\n");
}

NATIVE_PLUGIN(no_pending_count, "NoPendingCount", NP_BUILDS, NP_NFN, NP_NDATA, np_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&no_pending_count)
