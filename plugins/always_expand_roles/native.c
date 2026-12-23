// SPDX-License-Identifier: GPL-3.0-or-later
// AlwaysExpandRoles: a profile popout shows every role, with no "View All Roles" toggle. Same idea
// as Vencord's alwaysExpandRoles. Patched at start.

#include "native.addr.h"

NATIVE_PATCH_PLUGIN(always_expand_roles, "AlwaysExpandRoles", AER_BUILDS, AER_NFN, AER_NDATA,
    "profile popouts show every role");
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&always_expand_roles)
