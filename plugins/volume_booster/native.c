// SPDX-License-Identifier: GPL-3.0-or-later

#include "native.addr.h"

static void vb_install(const struct native_build *b) {
    if (!native_on("VolumeBooster")) return;
    if (native_patch_all(b)) fprintf(stderr, "[oncord] VolumeBooster: couldn't patch, off\n");
    else LOG("VolumeBooster: volumes go to 400 %%\n");
}

NATIVE_PLUGIN(volume_booster, "VolumeBooster", VB_BUILDS, VB_NFN, VB_NDATA, vb_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&volume_booster)
