// SPDX-License-Identifier: GPL-3.0-or-later
// AddAttachments: its question as a dialog (dialog.h).

#include "../../preload/native/dialog.h"
#include "native.addr.h"

static void aat_install(const struct native_build *b) {
    if (dl_add(b, "AddAttachments")) fprintf(stderr, "[oncord] AddAttachments: no dialog, it asks in a notice\n");
}

NATIVE_PLUGIN(add_attachments, "AddAttachments", DL_BUILDS, DL_NFN, CP_NDATA, aat_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&add_attachments)
