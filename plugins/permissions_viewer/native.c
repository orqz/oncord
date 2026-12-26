// SPDX-License-Identifier: GPL-3.0-or-later
// The person's permissions in this server, in the small profile, and the window with the
// permissions of roles and channels.

#include "../../preload/native/dialog.h"
#include "../../preload/native/profile.h"
#include "native.addr.h"

static void pv_install(const struct native_build *b) {
    if (dl_add(b, "PermissionsViewer")) fprintf(stderr, "[oncord] PermissionsViewer: no window\n");
}

static void pv_install_profile(const struct native_build *b) {
    if (pf_add(b, "PermissionsViewer", "native-profile-permissions.txt", PF_SMALL, 1))
        fprintf(stderr, "[oncord] PermissionsViewer: couldn't get into the profile\n");
}

// Registered twice, as the two parts have a table each: one still works where the other doesn't
// fit.
NATIVE_PLUGIN(permissions_viewer, "PermissionsViewer", DL_BUILDS, DL_NFN, CP_NDATA, pv_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&permissions_viewer)
NATIVE_PLUGIN(permissions_viewer_profile, "PermissionsViewer", PF_BUILDS, PF_NFN, PF_NDATA, pv_install_profile);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&permissions_viewer_profile)
