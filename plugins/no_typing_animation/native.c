// SPDX-License-Identifier: GPL-3.0-or-later
// NoTypingAnimation: the typing dots stand still. One
// branch is patched at start; the dots' animation clock still runs.

#include "native.addr.h"

NATIVE_PATCH_PLUGIN(no_typing_animation, "NoTypingAnimation", NTA_BUILDS, NTA_NFN, NTA_NDATA,
    "the typing dots stand still");
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&no_typing_animation)
