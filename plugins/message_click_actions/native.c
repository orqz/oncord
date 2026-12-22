// SPDX-License-Identifier: GPL-3.0-or-later

#include "native.addr.h"

#define MCA_NAME "MessageClickActions"

static struct timespec mca_seen = {-1, 0};
static int mca_edit = 1, mca_reply = 1, mca_modifier = 0;

static void mca_settings(void) {
    if (mca_seen.tv_sec == state_mtime.tv_sec && mca_seen.tv_nsec == state_mtime.tv_nsec) return;
    mca_seen = state_mtime;
    mca_edit = cp_read_setting(MCA_NAME, "enableDoubleClickToEdit", 1);
    mca_reply = cp_read_setting(MCA_NAME, "enableDoubleClickToReply", 1);
    mca_modifier = cp_read_setting(MCA_NAME, "requireModifier", 0);
}

// What a double click on a message does: CP_CMD_EDIT, CP_CMD_REPLY or -1.
static int mca_decide(int edit_shown, int reply_shown, int modifier_held) {
    if (mca_modifier && !modifier_held) return -1;
    if (edit_shown) return mca_edit ? CP_CMD_EDIT : -1;   // your own message
    if (reply_shown) return mca_reply ? CP_CMD_REPLY : -1;
    return -1;
}

static int mca_event(void *window, uint8_t *event, void *app) {
    uint32_t tag;
    memcpy(&tag, event, 4);
    if (tag != CP_TAG_MOUSE_DOWN || !cp_hover) return 0;
    uint64_t clicks;
    memcpy(&clicks, event + CP_MOUSE_CLICKS, 8);
    if (clicks != 2 || event[CP_MOUSE_BUTTON] != CP_LEFT || !native_on(MCA_NAME)) return 0;
    mca_settings();
    int cmd = mca_decide(cp_hover_edit, cp_hover_reply, event[CP_MOUSE_CMD] || event[CP_MOUSE_SHIFT]);
    if (cmd < 0) return 0;
    uint64_t message = cp_hover;
    if (!cp_run(cmd, message, window, app)) return 0;
    LOG("MessageClickActions: %s %llu\n", cmd == CP_CMD_EDIT ? "editing" : "replying to",
        (unsigned long long)message);
    return 1;
}

static void mca_install(const struct native_build *b) {
    if (cp_install(b, mca_event)) return;
    LOG("MessageClickActions: double click a message to edit or reply\n");
}

NATIVE_PLUGIN(message_click_actions, "MessageClickActions", MCA_BUILDS, CP_NFN, CP_NDATA, mca_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&message_click_actions)
