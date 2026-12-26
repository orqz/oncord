// SPDX-License-Identifier: GPL-3.0-or-later
// Moves the clouds on oncord's page. Every draw of the page asks for the next one, so it stops when
// the page closes or the sky rests (ui/strip.c). Goes after native/plugins.h.
#include "../native/redraw.h"

#define PAGE_VIEW 4        // redraw.h's slot: the settings page
#define SIDEBAR_VIEW 5

#define NEWS_STEP_MS 500   // still pictures, but news to wait for

static void draw_page_again(void) {
    rd_redraw(PAGE_VIEW);
    if (colours_settling()) rd_redraw(SIDEBAR_VIEW);
}

static void keep_drifting(void **cx) {
    if (!fits(B, APP_NOTIFY)) return;
    rd_set_notify(at(APP_NOTIFY));
    rd_start();
    rd_view(PAGE_VIEW, cx);
    // with still clouds: once more, when the bunny stops
    int sky = has_sky() ? (int)sky_left() : 0, wait = sky ? sky : NEWS_STEP_MS;
    if ((clouds_move() && sky) || colours_settling()) wait = DRIFT_STEP_MS;
    rd_after(wait, draw_page_again);
}

static int page_drawn;
static unsigned drawn_gen;
static void news_tick(void) {
    if (!page_drawn || state_gen() == drawn_gen) return;
    page_drawn = 0;
    rd_redraw(PAGE_VIEW);
}

static void watch_news(void **cx) {
    if (!fits(B, APP_NOTIFY)) return;
    rd_set_notify(at(APP_NOTIFY));
    rd_start();
    rd_on_tick(news_tick);
    rd_view(PAGE_VIEW, cx);
    page_drawn = 1;
    drawn_gen = state_ui()->gen;
}

#if !defined(__APPLE__) && !defined(_WIN32)   // macOS, Windows: in their native_builds.h
static const uint8_t SIDEBAR_START[17] = {
    0x55,
    0x41,
    0x57,
    0x41,
    0x56,
    0x41,
    0x55,
    0x41,
    0x54,
    0x53,
    0x48,
    0x81,
    0xec,
    0x00,
    0x10,
    0x00,
    0x00,
};
#endif

typedef struct {
    uint64_t w[4];
} any_element;   // more than two words, so every ABI returns it through a pointer, as Rust does
typedef any_element (*sidebar_fn)(void *self, void *a, void *b, void **cx);
static sidebar_fn orig_sidebar;

static any_element sidebar_hook(void *self, void *a, void *b, void **cx) {
    if (layout->state_is_self) sidebar_self = self;
    rd_view(SIDEBAR_VIEW, cx);
    any_element drawn = orig_sidebar(self, a, b, cx);
    check_rows();
    return drawn;
}

// where the render takes one more value (layout.h)
typedef any_element (*sidebar_more_fn)(void *self, void *a, uint32_t more, void *b, void **cx);
static any_element sidebar_more_hook(void *self, void *a, uint32_t more, void *b, void **cx) {
    if (layout->state_is_self) sidebar_self = self;
    rd_view(SIDEBAR_VIEW, cx);
    any_element drawn = ((sidebar_more_fn)(void *)orig_sidebar)(self, a, more, b, cx);
    check_rows();
    return drawn;
}

static void watch_sidebar(void) {
    void *with = layout->sidebar_has_more ? (void *)sidebar_more_hook : (void *)sidebar_hook;
    orig_sidebar = (sidebar_fn)hook_at(SIDEBAR_RENDER, SIDEBAR_START, with);
    if (!orig_sidebar) LOG("menu: couldn't hook the sidebar's render, picked colours show there late\n");
}
