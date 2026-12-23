// SPDX-License-Identifier: GPL-3.0-or-later
// SendTimestamps' button in the chat bar: types the next full hour between two backticks, to change
// and send. The Python half makes a timestamp of it. Vencord's button opens a window with a date
// picker, which Phoenix has no room for.

#include "native.addr.h"
#include "../../preload/native/composer.h"

static struct composer_rows st_rows = {{NULL, ST_UPGRADE, ST_DROP, ST_UPDATE}, ST_INSERT,
    ST_PANE_TYPE, ST_PANE_NAME, ST_EDITOR_NAME, ST_VTABLE, ST_EDITOR};

static int st_hour(void) {   // on this PC's clock
#if NATIVE_WINDOWS
    extern void __attribute__((ms_abi)) GetLocalTime(uint16_t *parts);
    uint16_t now[8] = {0};   // year, month, day of the week, day, hour, ...
    GetLocalTime(now);
    return now[4];
#else
    time_t now = time(NULL);
    struct tm t;
    return localtime_r(&now, &t) ? t.tm_hour : 0;
#endif
}

static int st_fill(struct chat_button *b) {
    b->icon = "Clock";
    b->tip = "Add a time";
    return native_setting_on("SendTimestamps", "replaceMessageContents", 1);
}

static void st_click(void *app, const uint8_t *pane) {
    char text[16];
    snprintf(text, sizeof text, "`%02d:00` ", (st_hour() + 1) % 24);
    if (!composer_type(&st_rows, app, pane, text)) LOG("SendTimestamps: no message box to type into\n");
}

static void st_install(const struct native_build *b) {
    st_rows.view.b = b;
    int in = !cb_add(b, "SendTimestamps", st_fill, st_click, -1);
    LOG("SendTimestamps: %s\n", in ? "a button in the chat bar" : "no button in the chat bar");
}

NATIVE_PLUGIN(send_timestamps, "SendTimestamps", ST_BUILDS, ST_NFN, ST_NDATA, st_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&send_timestamps)
