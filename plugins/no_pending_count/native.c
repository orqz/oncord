// SPDX-License-Identifier: GPL-3.0-or-later
// No count or dot for incoming friend requests, and none on the Home button for message requests.
// The row of the message requests keeps its number: Phoenix shows no row without it.

#include "native.addr.h"

static void np_install(const struct native_build *b) {
    if (!native_on("NoPendingCount")) return;
    struct native_build some = *b;
    if (!native_setting_on("NoPendingCount", "messageRequests", 1)) some.patch[NP_FRIENDS] = (struct native_patch){0};
    if (native_patch_all(&some)) {
        fprintf(stderr, "[oncord] NoPendingCount: couldn't patch the counts, off\n");
        return;
    }
    LOG("NoPendingCount: counts hidden\n");
}

NATIVE_PLUGIN(no_pending_count, "NoPendingCount", NP_BUILDS, NP_NFN, NP_NDATA, np_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&no_pending_count)
