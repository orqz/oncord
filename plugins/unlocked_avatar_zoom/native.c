// SPDX-License-Identifier: GPL-3.0-or-later
// UnlockedAvatarZoom: the avatar crop slider goes to 4x instead of 2x. Patched at start: the slider's range and the zoom the picture takes.

#include "native.addr.h"

NATIVE_PATCH_PLUGIN(unlocked_avatar_zoom, "UnlockedAvatarZoom", UAZ_BUILDS, UAZ_NFN, UAZ_NDATA,
    "the avatar crop zooms to 4x");
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&unlocked_avatar_zoom)
