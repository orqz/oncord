// SPDX-License-Identifier: GPL-3.0-or-later

#include "native.addr.h"

NATIVE_PATCH_PLUGIN(always_animate, "AlwaysAnimate", AA_BUILDS, AA_NFN, AA_NDATA,
    "emojis, GIFs and stickers always animate");
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&always_animate)
