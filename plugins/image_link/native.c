// SPDX-License-Identifier: GPL-3.0-or-later
// A message that is only the link of a picture or GIF shows the link too.

#include "native.addr.h"

NATIVE_PATCH_PLUGIN(image_link, "ImageLink", IL_BUILDS, IL_NFN, IL_NDATA, "links of pictures stay visible");
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&image_link)
