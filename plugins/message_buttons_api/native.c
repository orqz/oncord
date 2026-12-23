// SPDX-License-Identifier: GPL-3.0-or-later
// MessageButtonsAPI: plugins' buttons on the bar over a message and notes under it (message_bar.h).

#include "../../preload/native/message_bar.h"
#include "native.addr.h"

#define MB_NAME "MessageButtonsAPI"

static void mb_plugin_install(const struct native_build *b) {
    if (mb_install(b, MB_NAME)) fprintf(stderr, "[oncord] " MB_NAME ": couldn't hook the messages, off\n");
    else LOG(MB_NAME ": buttons on messages, and notes under them\n");
}

NATIVE_PLUGIN(message_buttons_api, "MessageButtonsAPI", MB_BUILDS, MB_NFN, MB_NDATA, mb_plugin_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&message_buttons_api)
