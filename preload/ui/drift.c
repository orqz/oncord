// SPDX-License-Identifier: GPL-3.0-or-later
#include "../native/redraw.h"

#define PAGE_VIEW 4        // redraw.h's slot: the settings page
#define DRIFT_STEP_MS 50

static void draw_page_again(void) { rd_redraw(PAGE_VIEW); }

static void keep_drifting(void **cx) {
    if (!fits(B, APP_NOTIFY)) return;
    rd_set_notify(at(APP_NOTIFY));
    rd_start();
    rd_view(PAGE_VIEW, cx);
    rd_after(DRIFT_STEP_MS, draw_page_again);
}
