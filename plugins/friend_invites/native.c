// SPDX-License-Identifier: GPL-3.0-or-later
// FriendInvites: your links in a dialog (dialog.h).

#include "../../preload/native/dialog.h"
#include "native.addr.h"

static void fri_install(const struct native_build *b) {
    if (dl_add(b, "FriendInvites")) fprintf(stderr, "[oncord] FriendInvites: no dialog, the list is a notice\n");
}

NATIVE_PLUGIN(friend_invites, "FriendInvites", DL_BUILDS, DL_NFN, CP_NDATA, fri_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&friend_invites)
