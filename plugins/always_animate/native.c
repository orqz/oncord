// SPDX-License-Identifier: GPL-3.0-or-later
// AlwaysAnimate: animated emojis, GIFs and stickers always move.
// Phoenix's getters for its three animation settings are patched at start to answer "animate".

#include "native.addr.h"

NATIVE_PATCH_PLUGIN(always_animate, "AlwaysAnimate", AA_BUILDS, AA_NFN, AA_NDATA,
    "emojis, GIFs and stickers always animate");
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&always_animate)
