// SPDX-License-Identifier: GPL-3.0-or-later
// ViewIcons: the picture in a dialog (dialog.h).

#include "../../preload/native/dialog.h"
#include "native.addr.h"

static void vic_install(const struct native_build *b) {
    if (dl_add(b, "ViewIcons")) fprintf(stderr, "[oncord] ViewIcons: no dialog, pictures open in the browser\n");
}

NATIVE_PLUGIN(view_icons, "ViewIcons", DL_BUILDS, DL_NFN, CP_NDATA, vic_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&view_icons)
