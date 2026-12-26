// SPDX-License-Identifier: GPL-3.0-or-later
// Where a build's structs, and the first bytes of its hooked functions, differ from the usual ones.
// ui/gpui.h names the fields.

struct layout {
    uint16_t style_divider, style_title;
    uint16_t button_icon, button_only_icon, button_size, button_variant;
    uint16_t image_moves;
    uint16_t input_placeholder, input_flags[5], input_mode, input_mode2, input_kind, input_rendered, input_id;
    uint16_t input_node_id, input_node_style;
    uint8_t sidebar_has_more;    // one more value, before its last two
    uint8_t state_is_self;       // the settings state is the sidebar's own `self`, not in its frame (logout_state)
    uint8_t switch_row_text;     // it takes its label as text, and an icon
    struct {
        uint16_t fn, n;          // n 0: no more of them
        uint8_t is[24];
    } starts[16];
};

static const struct layout USUAL = {
    .style_divider = 0x1b4,
    .style_title = 0xaec,
    .button_icon = 0x23a,
    .button_only_icon = 0x240,
    .button_size = 0x255,
    .button_variant = 0x25d,
    .image_moves = 0x9b,
    .input_placeholder = 0x150,
    .input_flags = {0x266, 0x267, 0x268, 0x269, 0x271},
    .input_mode = 0x279,
    .input_mode2 = 0x27b,
    .input_kind = 0x280,
    .input_rendered = 0x280,
    .input_id = 0x280,
    .input_node_id = 0x458,
    .input_node_style = 0x470,
};
static const struct layout *layout = &USUAL;

// For numbers only plugins need: what it is in the build of builds_canary.h. tools/re/plugins.py
// checks both.
#define NUMBER(usual, other) (layout == &USUAL ? (usual) : (other))

struct start {
    const uint8_t *is;
    size_t n;
};
static struct start start_of(int fn, const uint8_t *usual, size_t n) {
    for (size_t i = 0; i < sizeof layout->starts / sizeof *layout->starts && layout->starts[i].n; i++)
        if (layout->starts[i].fn == fn) return (struct start){layout->starts[i].is, layout->starts[i].n};
    return (struct start){usual, n};
}
#define START_OF(fn, usual) start_of(fn, usual, sizeof usual)
// tools/re/other.py reads which START belongs to which from these.
#define hook_at(fn, usual, detour) hook(at(fn), START_OF(fn, usual).is, START_OF(fn, usual).n, detour)
#define hook_call_at(fn, usual, detour) hook_call(at(fn), START_OF(fn, usual).is, START_OF(fn, usual).n, detour)
