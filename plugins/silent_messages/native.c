// SPDX-License-Identifier: GPL-3.0-or-later
// SilentMessages' button in the chat bar: the next message goes out silently. The Python half does it, and switches it off again after that message.

#include "native.addr.h"

static struct cb_switch smsg_switch = {"SilentMessages", "silent", 0, 0, 0, 0};

static int smsg_fill(struct chat_button *b) {
    b->on = cb_switch_on(&smsg_switch);
    b->narrow = 1;
    b->icon = b->on ? "BellSlash" : "Bell";
    b->tip = !b->on ? "Send silently" : native_setting_on("SilentMessages", "autoDisable", 1) ? "Your next message is silent"
                                                                                              : "Your messages are silent";
    return 1;
}
static void smsg_click(void *app, const uint8_t *pane) {
    (void)app;
    (void)pane;
    cb_switch_click(&smsg_switch);
}
static void smsg_tick(void) { cb_switch_tick(&smsg_switch); }

static void smsg_install(const struct native_build *b) {
    if (cb_add(b, "SilentMessages", smsg_fill, smsg_click, CB_WAIT)) {
        LOG("SilentMessages: no button in the chat bar\n");
        return;
    }
    rd_on_tick(smsg_tick);
    LOG("SilentMessages: a button in the chat bar\n");
}

NATIVE_PLUGIN(silent_messages, "SilentMessages", SMSG_BUILDS, CB_NFN, 0, smsg_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&silent_messages)
