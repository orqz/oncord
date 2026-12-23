// SPDX-License-Identifier: GPL-3.0-or-later
// PermissionsViewer: the person's permissions in this server, in the small profile (profile.h).

#include "../../preload/native/profile.h"
#include "native.addr.h"

static void pv_install(const struct native_build *b) {
    if (pf_add(b, "PermissionsViewer", "native-profile-permissions.txt", PF_SMALL, 1))
        fprintf(stderr, "[oncord] PermissionsViewer: couldn't get into the profile\n");
}

NATIVE_PLUGIN(permissions_viewer, "PermissionsViewer", PF_BUILDS, PF_NFN, PF_NDATA, pv_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&permissions_viewer)
