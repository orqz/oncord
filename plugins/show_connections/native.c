// SPDX-License-Identifier: GPL-3.0-or-later
// ShowConnections: the linked accounts in the small profile (profile.h).

#include "../../preload/native/profile.h"
#include "native.addr.h"

static void sco_install(const struct native_build *b) {
    if (pf_add(b, "ShowConnections", "native-profile-connections.txt", PF_SMALL, 2))
        fprintf(stderr, "[oncord] ShowConnections: couldn't get into the profile\n");
}

NATIVE_PLUGIN(show_connections, "ShowConnections", PF_BUILDS, PF_NFN, PF_NDATA, sco_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&show_connections)
