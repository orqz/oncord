// SPDX-License-Identifier: GPL-3.0-or-later

#include "native.addr.h"

NATIVE_PATCH_PLUGIN(plain_folder_icon, "PlainFolderIcon", PFI_BUILDS, PFI_NFN, PFI_NDATA,
    "closed folders show the folder glyph");
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&plain_folder_icon)
