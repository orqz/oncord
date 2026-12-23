// SPDX-License-Identifier: GPL-3.0-or-later
// DontRoundMyTimestamps: "x ago" labels are rounded down.
// Patched at start: the label code's round() becomes floor(), and its "next change" offset follows.

#include "native.addr.h"

static void drmt_install(const struct native_build *b) {
    if (!native_on("DontRoundMyTimestamps")) return;
    // floor and the 1.0 the patches point at (x86-64) were checked with the build
    if (native_patch_all(b)) fprintf(stderr, "[oncord] DontRoundMyTimestamps: couldn't patch, off\n");
    else LOG("DontRoundMyTimestamps: relative timestamps round down\n");
}

NATIVE_PLUGIN(dont_round_my_timestamps, "DontRoundMyTimestamps", DRMT_BUILDS, DRMT_NFN, DRMT_NDATA, drmt_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&dont_round_my_timestamps)
