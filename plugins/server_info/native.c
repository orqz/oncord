// SPDX-License-Identifier: GPL-3.0-or-later
// ServerInfo: its answer as a dialog (dialog.h).

#include "../../preload/native/dialog.h"
#include "native.addr.h"

static void svi_install(const struct native_build *b) {
    if (dl_add(b, "ServerInfo")) fprintf(stderr, "[oncord] ServerInfo: no dialog, it answers in a notice\n");
}

NATIVE_PLUGIN(server_info, "ServerInfo", DL_BUILDS, DL_NFN, CP_NDATA, svi_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&server_info)
