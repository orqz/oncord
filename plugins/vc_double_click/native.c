// SPDX-License-Identifier: GPL-3.0-or-later
// VoiceChatDoubleClick: a voice channel joins on a double click; a single click only opens its
// chat.

// A channel row's click goes through a small wrapper that calls Phoenix's navigation with its "join
// if it's a call" flag. The hook does the same, but sets the flag only for a second click within
// VDC_WINDOW_MS. So it can only hold a join back, never start one.

#include "native.addr.h"

#define VDC_WINDOW_MS 500

typedef void (*vdc_nav_fn)(void *nav, uint64_t channel, int join, void *x, void *cx);
typedef void (*vdc_side_fn)(void *nav, uint64_t channel, uint8_t source, void *x, void *cx);

static const struct native_build *vdc_b;
static vdc_side_fn vdc_orig;
static uint64_t vdc_last;      // the channel clicked once, 0 after a double click
static long long vdc_last_ms;

// Does this click join? One that does starts the count over. UI thread only.
static int vdc_click(uint64_t channel, long long now) {
    if (channel && channel == vdc_last && now >= vdc_last_ms && now - vdc_last_ms <= VDC_WINDOW_MS) {
        vdc_last = 0;
        return 1;
    }
    vdc_last = channel;
    vdc_last_ms = now;
    return 0;
}

static void vdc_hook(void *nav, uint64_t channel, uint8_t source, void *x, void *cx) {
    if (!nav || !native_on("VoiceChatDoubleClick")) {
        vdc_orig(nav, channel, source, x, cx);
        return;
    }
    int join = vdc_click(channel, oncord_now_ms());
    ((uint8_t *)nav)[VDC_SOURCE] = source;
    ((vdc_nav_fn)NATIVE_AT(vdc_b, VDC_NAVIGATE))(nav, channel, join, x, cx);
    ((uint8_t *)nav)[VDC_SOURCE] = 2;
}

static void vdc_install(const struct native_build *b) {
    vdc_b = b;
    vdc_orig = (vdc_side_fn)native_hook(b, VDC_SIDEBAR, (void *)vdc_hook);
    LOG("VoiceChatDoubleClick: %s\n", vdc_orig ? "hooked the channel list's click" : "couldn't hook");
    if (!vdc_orig) fprintf(stderr, "[oncord] VoiceChatDoubleClick: couldn't hook the channel list's click, off\n");
}

NATIVE_PLUGIN(vc_double_click, "VoiceChatDoubleClick", VDC_BUILDS, VDC_NFN, VDC_NDATA, vdc_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&vc_double_click)
