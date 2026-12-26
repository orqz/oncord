// SPDX-License-Identifier: GPL-3.0-or-later
// Phoenix never hears the F1 key. With Ctrl, Alt or Cmd it does.

#include "native.addr.h"

static int nf1_event(void *window, uint8_t *event, void *app) {
    (void)window, (void)app;
    uint32_t tag;
    memcpy(&tag, event, sizeof tag);
    if (tag != CP_TAG_KEY_DOWN || *(const size_t *)(event + CP_KEY_LEN) != 2) return 0;
    if (memcmp(*(const char *const *)(event + CP_KEY_PTR), "f1", 2)) return 0;
    if (event[CP_KEY_CTRL] || event[CP_KEY_ALT] || event[CP_KEY_PLATFORM]) return 0;
    return native_on("NoF1") ? CP_TAKE : 0;
}

static void nf1_install(const struct native_build *b) {
    LOG("NoF1: %s\n", cp_listen(b, nf1_event) ? "couldn't hook" : "F1 does nothing");
}

NATIVE_PLUGIN(no_f1, "NoF1", NF1_BUILDS, NF1_NFN, NF1_NDATA, nf1_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&no_f1)
