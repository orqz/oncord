// SPDX-License-Identifier: GPL-3.0-or-later
// Streamer Mode is on while your own stream runs. plugin.py writes native-streamer-mode.txt:
// @live<TAB>1 while you stream, 0 while you don't, empty until you're signed in
// @ours<TAB>1 if the plugin switched the mode on, so that only then it goes off again

#include "native.addr.h"

#define SMS_NAME "StreamerModeOnStream"

static void (*sms_set)(uint32_t on, uint32_t by_itself, void *app);
static uint8_t (*sms_get)(void *app);
static struct cr_table *sms_file;
static void *sms_app;           // the App, from the window's first event: there is only one
static int sms_live = -1;       // what the last tick saw: -1 not signed in

static int sms_option(const char *key) {
    const char *value = cr_opt(sms_file, key);
    return value && *value ? *value == '1' : -1;
}

static void sms_tick(void) {
    if (!sms_app || !native_on(SMS_NAME)) return;
    cr_reload(sms_file);
    int live = sms_option("live");
    if (live == sms_live) return;
    sms_live = live;
    if (live < 0 || (!live && sms_option("ours") != 1)) return;
    int change = (sms_get(sms_app) & 1) != live;
    if (change) sms_set((uint32_t)live, 0, sms_app);
    if (change || !live) panel_request(SMS_NAME, live ? "ours 1" : "ours 0");
    LOG(SMS_NAME ": %s\n", !change ? "nothing to do" : live ? "on"
                                                            : "off again");
}

static int sms_event(void *window, uint8_t *event, void *app) {
    (void)window, (void)event;
    if (!sms_app) {
        sms_app = app;
        rd_start();
    }
    return 0;
}

static void sms_install(const struct native_build *b) {
    sms_file = cr_table("native-streamer-mode.txt");
    sms_set = (void (*)(uint32_t, uint32_t, void *))NATIVE_AT(b, SMS_SET);
    sms_get = (uint8_t (*)(void *))NATIVE_AT(b, SMS_GET);
#if NATIVE_LINUX
    if (b->fn[SMS_WAIT].addr) rd_set_wait(b, SMS_WAIT);
#endif
    int off = cp_listen(b, sms_event) || rd_on_tick(sms_tick);
    LOG(SMS_NAME ": %s\n", off ? "couldn't hook" : "waits for your stream");
}

NATIVE_PLUGIN(streamer_mode_on_stream, "StreamerModeOnStream", SMS_BUILDS, SMS_NFN, SMS_NDATA, sms_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&streamer_mode_on_stream)
