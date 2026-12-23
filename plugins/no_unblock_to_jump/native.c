// SPDX-License-Identifier: GPL-3.0-or-later
// NoUnblockToJump: a jump to a message by someone you blocked or ignored goes through. Only the refusal is patched out, at start: nobody gets unblocked, and
// the likely-spammer warning stays.

#include "native.addr.h"

static void nu_install(const struct native_build *b) {
    if (!native_on("NoUnblockToJump")) return;
    if (native_patch_all(b)) {
        fprintf(stderr, "[oncord] NoUnblockToJump: couldn't patch the jump check, off\n");
        return;
    }
    LOG("NoUnblockToJump: jumps to blocked or ignored people's messages go through\n");
}

NATIVE_PLUGIN(no_unblock_to_jump, "NoUnblockToJump", NU_BUILDS, NU_NFN, NU_NDATA, nu_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&no_unblock_to_jump)
