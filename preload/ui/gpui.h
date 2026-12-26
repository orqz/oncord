// SPDX-License-Identifier: GPL-3.0-or-later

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
typedef void *(*switch_row_text_fn)(const char *id, size_t id_len, const char *label, size_t label_len, uint16_t icon,
    void *desc, uint32_t checked, void *style);   // layout.h: switch_row_text. icon 0xffff: none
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

// From what Phoenix's own code writes there
#define STYLE_DIVIDER (layout->style_divider)          // style: the divider's colour (u32)
#define STYLE_TITLE (layout->style_title)              // style: TITLE_TEXT's colour (u32)
#define BUTTON_ICON (layout->button_icon)              // button: its icon's index (u16), 0xffff none
#define BUTTON_ONLY_ICON (layout->button_only_icon)    // button: a square with just this icon (u16), 0xfffe: it has a label
#define BUTTON_SIZE (layout->button_size)              // button: 0, 1, 2 are 24, 32, 40 px high (u8)
#define BUTTON_VARIANT (layout->button_variant)        // button: 0 blue, 1 grey, 3 red, 8 no background until you point at it (u8)
#define IMAGE_MOVES (layout->image_moves)              // image leaf: play its frames (u8); +0x50 may name a still for meanwhile
#define INPUT_PLACEHOLDER (layout->input_placeholder)  // text input: the text shown while it's empty
#define INPUT_FLAGS (layout->input_flags)              // text input: 5 flags
#define INPUT_MODE (layout->input_mode)                // text input: 2, as the sign-in form's email field
#define INPUT_MODE2 (layout->input_mode2)              //   and 0 here
#define INPUT_KIND (layout->input_kind)                // text input: 2 (u64), then 0x18 bytes of zeros
#define INPUT_RENDERED (layout->input_rendered)        // rendered input: its first part; its id follows,
#define INPUT_ID (layout->input_id)                    //   0x18 bytes, then the rest (0x1d8 bytes)
#define INPUT_NODE_ID (layout->input_node_id)          // the node's copy: the id after both parts
#define INPUT_NODE_STYLE (layout->input_node_style)    //   and the style after that

static uint8_t *theme_style(void *cx) {
    return (uint8_t *)theme_colours(((theme_fn)at(THEME))(cx) + THEME_COLOURS);
}
