// SPDX-License-Identifier: GPL-3.0-or-later
// ColorSighted: every status mark is a round dot in its own colour. Patched at start: the three functions that pick the shape see every status as
// online.

#include "native.addr.h"

NATIVE_PATCH_PLUGIN(color_sighted, "ColorSighted", CS_BUILDS, CS_NFN, CS_NDATA,
    "status marks are round");
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&color_sighted)
