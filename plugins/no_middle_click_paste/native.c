// SPDX-License-Identifier: GPL-3.0-or-later
// NoMiddleClickPaste: a middle click doesn't paste the primary selection. App::read_from_primary answers None. Linux only: no other system has one.

#include "native.addr.h"

#if NATIVE_LINUX
// App::read_from_primary(out: &mut Option<ClipboardItem>, app) -> out (System V sret)
typedef void *(*nmcp_read_fn)(void *out, void *app);
static nmcp_read_fn nmcp_orig;

static void *nmcp_read(void *out, void *app) {
    if (native_on("NoMiddleClickPaste")) {
        *(int64_t *)out = -1;   // None
        return out;
    }
    return nmcp_orig(out, app);
}
#endif

static void nmcp_install(const struct native_build *b) {
#if NATIVE_LINUX
    nmcp_orig = (nmcp_read_fn)native_hook(b, NMCP_READ_PRIMARY, (void *)nmcp_read);
    LOG("NoMiddleClickPaste: %s\n", nmcp_orig ? "hooked" : "couldn't hook");
#else
    (void)b;
#endif
}

NATIVE_PLUGIN(no_middle_click_paste, "NoMiddleClickPaste", NMCP_BUILDS, NMCP_NFN, NMCP_NDATA, nmcp_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&no_middle_click_paste)
