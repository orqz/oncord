// SPDX-License-Identifier: GPL-3.0-or-later
// MutedServersActivityBadge: muted servers keep the voice/stream/stage/activity badge on their
// icon. The badge's mute check is patched at
// start; unread dots, mention counts and notifications use other paths.

#include "native.addr.h"

NATIVE_PATCH_PLUGIN(muted_servers_activity_badge, "MutedServersActivityBadge", MSAB_BUILDS, MSAB_NFN, MSAB_NDATA,
    "muted servers keep their activity badge");
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&muted_servers_activity_badge)
