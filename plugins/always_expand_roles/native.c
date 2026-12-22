// SPDX-License-Identifier: GPL-3.0-or-later

#include "native.addr.h"

NATIVE_PATCH_PLUGIN(always_expand_roles, "AlwaysExpandRoles", AER_BUILDS, AER_NFN, AER_NDATA,
    "profile popouts show every role");
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&always_expand_roles)
