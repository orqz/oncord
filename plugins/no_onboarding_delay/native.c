// SPDX-License-Identifier: GPL-3.0-or-later
// A new server's questions come at once.

#include "native.addr.h"

NATIVE_PATCH_PLUGIN(no_onboarding_delay, "NoOnboardingDelay", NOD_BUILDS, NOD_NFN, NOD_NDATA,
    "no wait before a server's questions");
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&no_onboarding_delay)
