// SPDX-License-Identifier: GPL-3.0-or-later

#include "native.addr.h"

NATIVE_PATCH_PLUGIN(unlocked_avatar_zoom, "UnlockedAvatarZoom", UAZ_BUILDS, UAZ_NFN, UAZ_NDATA,
    "the avatar crop zooms to 4x");
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&unlocked_avatar_zoom)
