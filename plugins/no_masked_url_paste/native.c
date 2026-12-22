// SPDX-License-Identifier: GPL-3.0-or-later

#include "native.addr.h"

NATIVE_PATCH_PLUGIN(no_masked_url_paste, "NoMaskedUrlPaste", NMUP_BUILDS, NMUP_NFN, NMUP_NDATA,
    "links pasted over a selection stay plain");
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&no_masked_url_paste)
