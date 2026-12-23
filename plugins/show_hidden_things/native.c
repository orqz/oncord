// SPDX-License-Identifier: GPL-3.0-or-later
// ShowHiddenThings: marks on people who are timed out.

#include "native.addr.h"
#include "native.chat.c"

static void sht_install(const struct native_build *b) {
    if (htc_install(b)) fprintf(stderr, "[oncord] ShowHiddenThings: couldn't mark names in chat, only in the menus\n");
    else LOG("ShowHiddenThings: timeouts in chat\n");
}

NATIVE_PLUGIN(show_hidden_things, "ShowHiddenThings", HTC_BUILDS, HTC_NFN, HTC_NDATA, sht_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&show_hidden_things)
