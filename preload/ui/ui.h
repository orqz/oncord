// SPDX-License-Identifier: GPL-3.0-or-later

// Phoenix's order; tools/re/phx.py can list them.
#define PAGE_CONNECTED_APPS 19   // its sidebar row's click is the one oncord's rows borrow
#define PAGE_PHOENIX 16   // Discord's own page, for some with a row of its own: oncord's lives here too

static int our_page = PAGE_PHOENIX;
enum {
    TAB_ONCORD,
    TAB_PLUGINS,
    TAB_THEMES,
    TAB_UPDATER,
    TAB_BACKUP,
    NTABS
};
static int oncord_tab = TAB_PLUGINS;
static int last_page = -1;
static int page_is_ours;
static char *page_name;          // what Phoenix calls page 16: 7 bytes that name_page() sets, or NULL
static size_t max_rows = (size_t)-1;

// Our click messages are SystemMsg with our own tag: VIEW_MSG + a plugin's index (OPTION + an
// option's), see msg_rc_retag in page.c
#define VIEW_MSG 0x4f4e0000u   // well past SystemMsg's own variants
static long building = -1;   // the switch being built (MSG_RC hook), or -1
#define BUTTON_MSG 0x8000
// What a button does, plus its number: ACT_SHOW + SHOW_ALL..., ACT_OPEN + a plugin's index,
// ACT_CHOICE + setting * 16 + choice, the others + a setting's index.
enum {
    SHOW_ALL,
    SHOW_ON,
    SHOW_OFF,
    NSHOWN
};
enum {
    ACT_BACK = 0x40,
    ACT_SHOW = 0x50,
    ACT_NEWS = 0x60,
    ACT_RISK_YES,
    ACT_RISK_NO,
    ACT_TYPE = 0x80,   // + 1 + a type's place in types (page.c)
    ACT_CHOICE = 0x100,
    ACT_OPEN = 0x4000,
    ACT_EDIT = 0x5000,
    ACT_SAVE = 0x6000,
    ACT_RESET = 0x7000,
    ACT_COLOUR = 0x7700,
    ACT_SWATCH = ACT_COLOUR,   // + the place in the grid
    ACT_STEP = 0x7800,         // + channel * 4 + step
    ACT_LEVEL = 0x7900,        // + channel * 16 + place on the bar
    ACT_PART = 0x7a00,         // + a part of Discord, as in COLOUR_PARTS
    ACT_EDITING = 0x7a10,
    ACT_PICK_CLOSE = 0x7a1f,
    ACT_PICK_OPEN = 0x7a20,    // + setting's place among its plugin's settings
    ACT_PICK_RM = 0x7b00,      // + setting * PICK_STRIDE + selected bot
    ACT_PICK_ADD = 0x9d80,     // + setting * PICK_STRIDE + shown suggestion
    ACT_END = 0xc000
};
#define SETTING 0x14000   // + its index (plugins from 0, OPTION + an option's)
#define DRIFT_STEP_MS 100
