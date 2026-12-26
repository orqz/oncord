// SPDX-License-Identifier: GPL-3.0-or-later
// A button in the chat bar: whether others see you typing.

#include "native.addr.h"

static struct cb_switch styp_switch = {"SilentTyping", "isEnabled", 1, 0, 0, 0};

static int styp_fill(struct chat_button *b) {
    b->on = cb_switch_on(&styp_switch);
    b->icon = b->on && svg_hooked ? KEYBOARD_OFF_ICON : "Keyboard";
    b->tip = b->on ? "Your typing is hidden" : "Hide your typing";
    return native_setting_on("SilentTyping", "showIcon", 1);
}
static void styp_click(void *app, const uint8_t *pane) {
    (void)app;
    (void)pane;
    cb_switch_click(&styp_switch);
}
static void styp_tick(void) { cb_switch_tick(&styp_switch); }

static void styp_install(const struct native_build *b) {
    if (cb_add(b, "SilentTyping", styp_fill, styp_click, CB_WAIT)) {
        LOG("SilentTyping: no button in the chat bar\n");
        return;
    }
    rd_on_tick(styp_tick);
    LOG("SilentTyping: a button in the chat bar\n");
}

NATIVE_PLUGIN(silent_typing, "SilentTyping", STYP_BUILDS, CB_NFN, 0, styp_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&silent_typing)
