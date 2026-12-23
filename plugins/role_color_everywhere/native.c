// SPDX-License-Identifier: GPL-3.0-or-later
// RoleColorEverywhere: a user's @mention in the member's role colour (mentions.h). The colour comes from the walk's own
// resolver, so it is the right server's.

#include "../../preload/native/mentions.h"
#include "native.addr.h"

static int rce_style(uint64_t user, uint8_t *style) {
    if (!native_on("RoleColorEverywhere")) return 0;
    if (mn_u32(style + MN_VARIANT_AT) != MN_PLAIN) return 0;   // not asked when it can't be used
    return mn_recolour(style, mn_member_colour(user));
}

static void rce_install(const struct native_build *b) {
    if (mn_hook_style(b, RCE_WALK, RCE_RUN, rce_style)) fprintf(stderr, "[oncord] RoleColorEverywhere: couldn't hook, off\n");
    else LOG("RoleColorEverywhere: colours user mentions\n");
}

NATIVE_PLUGIN(role_color_everywhere, "RoleColorEverywhere", RCE_BUILDS, RCE_NFN, RCE_NDATA, rce_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&role_color_everywhere)
