// SPDX-License-Identifier: GPL-3.0-or-later
// MutualGroupDMs: the group chats you share, in the full profile (profile.h).

#include "../../preload/native/profile.h"
#include "native.addr.h"

static void mgd_install(const struct native_build *b) {
    if (pf_add(b, "MutualGroupDMs", "native-profile-groups.txt", PF_FULL, 3))
        fprintf(stderr, "[oncord] MutualGroupDMs: couldn't get into the profile\n");
}

NATIVE_PLUGIN(mutual_group_dms, "MutualGroupDMs", PF_BUILDS, PF_NFN, PF_NDATA, mgd_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&mutual_group_dms)
