// SPDX-License-Identifier: GPL-3.0-or-later
// Translate's button in the chat bar: whether what you send is translated first (plugin.py does it).

#include "native.addr.h"

static struct cb_switch tr_switch = {"Translate", "autoTranslate", 0, 0, 0, 0};

static int tr_fill(struct chat_button *b) {
    b->on = cb_switch_on(&tr_switch);
    b->icon = "Language";
    b->narrow = b->on;   // never hidden while it's on
    b->tip = b->on ? "Your messages are translated" : "Translate your messages";
    return 1;
}
static void tr_click(void *app, const uint8_t *pane) {
    (void)app;
    (void)pane;
    cb_switch_click(&tr_switch);
}
static void tr_tick(void) { cb_switch_tick(&tr_switch); }

static void tr_install(const struct native_build *b) {
    if (cb_add(b, "Translate", tr_fill, tr_click, CB_WAIT)) {
        LOG("Translate: no button in the chat bar\n");
        return;
    }
    rd_on_tick(tr_tick);
    LOG("Translate: a button in the chat bar\n");
}

NATIVE_PLUGIN(translate, "Translate", TR_BUILDS, CB_NFN, 0, tr_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&translate)
