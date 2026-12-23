// SPDX-License-Identifier: GPL-3.0-or-later
// The page's own state: which Settings page is oncord's, and which tab shows.

// Settings page numbers (Phoenix's order; tools/re/phx.py can list them).
#define PAGE_CONNECTED_APPS 19   // its sidebar row's click is the one oncord's rows borrow
#define PAGE_PHOENIX 16   // Discord's "Phoenix" page, for some with a row of its own: oncord's lives here too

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
static int page_is_ours;         // page 16 was opened by oncord's row, not Discord's
static char *page_name;          // what Phoenix calls page 16: 7 bytes that name_page() sets, or NULL
static size_t max_rows = (size_t)-1;   // the most switches a page shows (fewer in the showcase)

// Our click messages are SystemMsg with our own tag: VIEW_MSG + a plugin's index (OPTION + an
// option's), set while we build its switch row (`building`, see msg_rc_retag in page.c)
#define VIEW_MSG 0x4f4e0000u   // well past SystemMsg's own variants
static long building = -1;   // the switch being built (MSG_RC hook), or -1
// The page's buttons, from BUTTON_MSG on. BUTTON_CLICK Rc's the message we hand it, with our tag.
#define BUTTON_MSG 0x8000
// What a button does, plus its number: ACT_SHOW + SHOW_ALL..., ACT_OPEN + a plugin's index,
// ACT_CHOICE + setting * 16 + choice, the others + a setting's index. ACT_COLOUR on: the open
// picker's buttons (ui/colours.c).
enum {
    SHOW_ALL,
    SHOW_ON,
    SHOW_OFF,
    NSHOWN
};
enum {
    ACT_BACK = 0x40,
    ACT_SHOW = 0x50,
    ACT_NEWS = 0x60,   // Updater: all changes, or a few
    ACT_TYPE = 0x80,   // Plugins: all types, + 1 + a type's place in types (page.c)
    ACT_CHOICE = 0x100,
    ACT_OPEN = 0x4000,
    ACT_EDIT = 0x5000,
    ACT_SAVE = 0x6000,
    ACT_RESET = 0x7000,
    ACT_COLOUR = 0x7700,
    ACT_SWATCH = ACT_COLOUR,   // + the place in the grid
    ACT_STEP = 0x7800,         // + channel * 4 + step
    ACT_LEVEL = 0x7900,        // + channel * 16 + place on the bar
    ACT_END = 0x7a00
};
#define SETTING 0x14000   // a setting's switch: SETTING + its index (plugins from 0, OPTION + an option's)
#define DRIFT_STEP_MS 100   // between two draws of the drifting clouds: 1 px at 100 %
