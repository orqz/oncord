// SPDX-License-Identifier: GPL-3.0-or-later
// The page's own state: which Settings page is oncord's, and which tab shows.

// Settings page numbers (Phoenix's order; tools/re/phx.py can list them).
#define PAGE_CONNECTED_APPS 19   // its sidebar row's click is the one oncord's rows borrow
#define PAGE_PHOENIX 16

static int our_page = PAGE_PHOENIX;
// oncord's tabs, as its sidebar rows
enum {
    TAB_ONCORD,
    TAB_PLUGINS,
    TAB_THEMES,
    TAB_UPDATER,
    TAB_BACKUP,
    NTABS
};
static int oncord_tab = TAB_PLUGINS;   // which tab its page shows
static int last_page = -1;       // the settings page on screen
static size_t max_rows = (size_t)-1;   // the most switches a page shows (fewer in the showcase)

#define VIEW_MSG 0x4f4e0000u   // well past SystemMsg's own variants
static long building = -1;   // the switch being built (MSG_RC hook), or -1
#define BUTTON_MSG 0x8000
