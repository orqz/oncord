// SPDX-License-Identifier: GPL-3.0-or-later
// Types and struct offsets of the Phoenix (GPUI) functions the page calls.

typedef void *(*div_new_fn)(void *out, const void *location);
typedef void *(*into_any_fn)(void *out, void *div);
typedef void *(*translate_fn)(void *out, const char *key, size_t key_len, uint64_t hash, const void *fallback);
typedef void *(*alloc_fn)(size_t size, size_t align);

// Rust values move by copying their bytes, so every step writes a new buffer, bigger than any of
// them.
typedef uint8_t buf[0x300] __attribute__((aligned(16)));

typedef void (*push_fn)(void *children, void *element);
// Calls a Phoenix function that returns its value through its first argument (macOS: x8)
#ifndef CALL_OUT
#define CALL_OUT(f, out, ...) (f)((out), __VA_ARGS__)
#endif

typedef void *(*node0_fn)(void);
typedef void *(*node1_fn)(void *node);
typedef void *(*node2_fn)(void *parent, void *child);
typedef void *(*gap_fn)(void *node, float gap);
typedef float (*rem_fn)(uint8_t n);
typedef void *(*node_text_fn)(void *text, void *style);
typedef void *(*switch_row_fn)(const char *id, size_t id_len, void *label, void *desc,
    uint32_t checked, uint32_t disabled, void *style);
typedef void *(*wrap_node_fn)(const char *key, size_t key_len, void *row);
typedef void *(*group_fn)(void *rows);
typedef void *(*text_style_fn)(void *node, uint16_t text_style);
typedef void *(*text_color_fn)(void *node, uint32_t rgba);
typedef void *(*text_set_fn)(void *node, void *text);
typedef void *(*divider_fn)(void *style);
typedef void *(*node_f_fn)(void *node, float px);
typedef void *(*node_u_fn)(void *node, uint32_t rgba);
typedef void *(*button_new_fn)(void *out, const char *id, size_t id_len, void *label);
typedef void *(*button_click_fn)(void *out, void *button, void *msg);
typedef void *(*button_render_fn)(void *button, void *style);
typedef void *(*node_id_fn)(void *node, const char *id, size_t id_len);
typedef void *(*svg_new_fn)(void *out, const char *path, size_t len, float size);
typedef void *(*svg_child_fn)(void *node, void *svg);
typedef uint8_t *(*theme_fn)(void *cx);

// Offsets in Phoenix's structs, from what its own code writes there (macOS draws its own page)
#define STYLE_DIVIDER 0x1b4        // style: the divider's colour (u32)
#define STYLE_TITLE 0xaec          // style: TITLE_TEXT's colour (u32)
#define BUTTON_ICON 0x23a          // button: its icon's index (u16), 0xffff none
#define BUTTON_ONLY_ICON 0x240     // button: a square with just this icon (u16), 0xfffe: it has a label
#define BUTTON_SIZE 0x255          // button: 0, 1, 2 are 24, 32, 40 px high (u8)
#define BUTTON_VARIANT 0x25d       // button: 0 blue, 1 grey, 3 red, 8 no background until you point at it (u8)
#define IMAGE_MOVES 0x9b           // image leaf: play its frames (u8); +0x50 may name a still for meanwhile
#define INPUT_PLACEHOLDER 0x150    // text input: the text shown while it's empty
#define INPUT_FLAGS 0x266          // text input: 4 flags in a row, and one more at +0x271
#define INPUT_FLAG5 0x271
#define INPUT_MODE 0x279           // text input: 2, as the sign-in form's email field
#define INPUT_MODE2 0x27b          //   and 0 here
#define INPUT_KIND 0x280           // text input: 2 (u64), then 0x18 bytes of zeros
#define INPUT_RENDERED 0x280       // rendered input: its first part; its id follows,
#define INPUT_ID 0x280             //   0x18 bytes, then the rest (0x1d8 bytes)
#define INPUT_NODE_ID 0x458        // the node's copy: the id after both parts
#define INPUT_NODE_STYLE 0x470     //   and the style after that

// The style Phoenix's views draw with: the theme's colours.
static uint8_t *theme_style(void *cx) {
    return (uint8_t *)theme_colours(((theme_fn)at(THEME))(cx) + THEME_COLOURS);
}
