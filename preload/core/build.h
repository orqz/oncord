// SPDX-License-Identifier: GPL-3.0-or-later
// The Phoenix functions oncord uses (enum fn), where they are in one build (struct build), and
// the running build (B). The tables: builds_linux.h, windows/ and macos/native_builds.h.

// Phoenix functions, with their arguments

enum {
    DIV_NEW,         // div(out, &Location) -> Div (0x88 bytes)
    DIV_INTO_ANY,    // Div::into_any_element(out, div) -> AnyElement (32 bytes)
    TRANSLATE,       // t!(out, key, key_len, key_hash, &fallback) -> SharedString (24 bytes)
    RUST_ALLOC,      // __rust_alloc(size, align) -> ptr: Rust frees what we give it, so Rust allocates it
    PAGE_SELECTED,   // selected(page: u8) -> u8: which sidebar row is lit for a page
    // the oncord category in the Settings sidebar
    SIDEBAR_ROW,     // row(out, id, id_len, &label, icon: u16, selected, danger, &closure) -> entry (Log Out's)
    SIDEBAR_LOGOUT,  // the sidebar render's Log Out step: its stack layout (Vec of 0xa8-byte entries) is relied on
    VEC_GROW,        // grow the sidebar's Vec<Entry> by at least one
    NMENU,
    // display names (platform indicators); checked apart from the rest
    NAME_RENDER = NMENU, // DisplayName::render(out: AnyElement, self, window, cx): every display name
    ICON_RENDER,     // mana Icon::render(out: AnyElement, &Icon, &style, cx)
    THEME,           // cx -> theme state (where an icon's style comes from)
    NAME_VIEW,       // the element around a DisplayName: request_layout(out, self, .., window, ..)
    // used by several features; each checks what it uses
    CHILDREN_PUSH,   // the push onto a Div's children (div + 0x40, &AnyElement)
    DIV_FLEX,        // Div::flex(out, div) -> Div: display flex
    DIV_FLEX_COL,    // Div::flex_col(out, div) -> Div: children top to bottom
    // the oncord page where settings pages are views made of nodes (2.0.101989 on)
    PHX_RENDER,      // PhoenixPage::render(&page, &cx) -> node: oncord's page shows in its place
    SIDEBAR_RENDER,  // the sidebar's render: its frame (settings state, Log Out's entry) is relied on
    NODE_NEW,        // () -> node (Rc<RefCell<NodeData>>): an empty div
    NODE_ADD,        // (parent, child) -> parent
    NODE_FLEX,       // (node) -> node: display flex
    NODE_COL,        // (node) -> node: children top to bottom
    NODE_GAP,        // (node, gap: f32) -> node
    REM,             // (n: u8) -> f32: n spacing units, in pixels
    TITLE_TEXT,      // (&SharedString, style) -> node: a page title
    DESC_TEXT,       // (&SharedString, style) -> node: a page description
    SWITCH_ROW,      // the System page's switch row: (id, id_len, &label, &desc, checked, disabled, style) -> node
    SETTING_WRAP,    // (key, key_len, row) -> node: a row as a "setting"
    GROUP,           // (&Vec<node>) -> node: rows in a card, lines between them
    MSG_RC,          // Rc::new(SystemMsg): the switch row's click message
    PHX_MSG,         // PhoenixPage's message handler: (&page, &Rc<dyn Any>, cx, window)
    PHX_MSG2,        // the same, by value
    SVG_RENDER,      // gpui's SvgRenderer::render(out, &args): loads the svg by path unless args bring the bytes
    STR_OF,          // SharedString -> &str (ptr, len)
    NVIEW,
    // for testing: ONCORD_NATIVE_SHOWCASE (see install_showcase)
    LOGIN_FORM = NVIEW, // the sign-in form: (&view, ?, style) -> node
    LOGIN_MSG,       // the sign-in view's message handler: (&view, &Rc<dyn Any>, cx, window)
    NODE_FULL,       // (node) -> node: full width and height of its parent
    QR_COLUMN,       // the sign-in screen's QR code side: (...) -> node
    NSHOW,
    // section headings and the lines between sections: all four or none
    TEXT_STYLE = NSHOW, // (node, style: u16) -> node: one of the theme's text styles (DESC_TEXT's is 15)
    TEXT_COLOR,      // (node, rgba: u32) -> node: text colour
    TEXT_SET,        // (node, &SharedString) -> node: the node's text
    DIVIDER,         // (style) -> node: the line Discord draws between a page's sections
    // cards and buttons (with the four above: all or none)
    BG,              // (node, rgba) -> node: background
    BORDER_1,        // (node) -> node: a 1px border
    BORDER_COLOR,    // (node, rgba) -> node
    ROUNDED,         // (node, px) -> node: corner radius
    PAD,             // (node, px) -> node: padding
    SIZE,            // (node, px) -> node: width and height
    FLEX_WRAP,       // (node) -> node
    ITEMS_CENTER,    // (node) -> node
    ITEMS_START,     // (node) -> node
    FLEX_1,          // (node) -> node: grow and shrink, from 0
    FLEX_NONE,       // (node) -> node: its own size
    BUTTON_NEW,      // (out, id, id_len, &label) -> Button (0x260 bytes)
    BUTTON_CLICK,    // (out, &button, &SystemMsg) -> Button: Rc's the message for its click
    BUTTON_RENDER,   // (&button, style) -> node
    NODE_ID,         // (node, id, id_len) -> node
    MIN_W,           // (node, px) -> node: min width (0: may shrink below its text)
    OVERFLOW_HIDDEN, // (node) -> node
    JUSTIFY_CENTER,  // (node) -> node
    SVG_NEW_STR,     // (out, path, path_len, size px) -> Svg (0x38 bytes)
    FLEX_ROW,        // (node) -> node: children left to right
    SVG_CHILD,       // (node, &Svg) -> node: draws the svg (by path) as a mask in its colour
    APP_NOTIFY,      // (app, id lo, id hi): gpui App::notify, redraws a view (not part of the looks)
    // the Plugins search box: the sign-in form's email field, a text input node
    INPUT_NEW,       // (out[0x478], id, id_len, &String value) -> the input's settings
    INPUT_RENDER,    // (out[0x470], &settings) -> the input, built
    INPUT_NODE,      // (&{built, style}) -> node
    // WhoReacted: avatars beside each reaction
    REACTION_SLOT,   // a reaction pill's slot: (out: Div, &{Rc<dyn Fn> pill closure, ..}, window, &cx)
    PILL_CONTENTS,   // a pill's emoji + count row: (row: node, &parts) -> node
    NODE_IMAGE,      // an image leaf: (out, &url: small string, side: f32, round: bool)
    NODE_PUSH,       // a node's child: (node, &leaf) -> node, takes the leaf
    NODE_MARGIN_LEFT,// (node, px: f32) -> node
    CURRENT_VIEW,    // Window::current_view(): not called, its bytes prove where the views being drawn are
    // QuickCSS: changed colours show everywhere (both optional)
    SYNC_THEMES,     // (NULL, app) -> bool: what Phoenix calls when you pick another theme
    REFRESH,         // (app): gpui App::refresh_windows, draws every window in full
    PAGE_SCROLL,     // (id, id_len, node, bool) -> node: the box a Settings page scrolls in (optional)
    PAINT_QUAD,      // (window, &PaintQuad): gpui Window::paint_quad, every box Phoenix paints (optional: gradients)
    NALL
};

// One Phoenix build: its functions and the few data offsets that move between builds.
// Address 0: not known in that build, and what needs it stays off.
struct fn {
    uintptr_t addr;
    size_t len;
    uint64_t fnv;
};
struct build {
    const char *version;
    struct fn fn[NALL];
    uintptr_t div_location;   // the `Location` (file, line, column) Discord's switch row passes to div()
    uintptr_t icon_list;      // -> {ptr, count}: Phoenix's icons (see find_icons)
    uint32_t state_page;      // settings state: which page is open (one byte)
    long logout_entries;      // the sidebar's Vec, from Log Out's entry, in the sidebar render's frame
    uintptr_t msg_vtable;     // SystemMsg's dyn Any vtable (the switch row's click message)
    long logout_state;        // -> settings state, from Log Out's entry, in the sidebar render's frame
    uintptr_t input_msg_vtable; // the text input's "text changed" message, its dyn Any vtable
    uintptr_t token_names;    // QuickCSS: the colour tokens' names, &[&str] in palette order (see palette_names)
    uint32_t ntokens;         //   how many
    uint64_t tokens_fnv;      //   fnv1a of every name, each followed by '\n'
    uintptr_t themes;         //   Phoenix's built-in themes, an array in its own data (see palette_builtin)
};

#ifdef __APPLE__
#include "../../macos/native_builds.h"   // macOS builds: other code, other addresses
#else
// tools/re/port.py finds the functions of a new build. The rest (offsets, the Log Out step) is
// found by hand with tools/re/phx.py.
#ifdef _WIN32
#include "../../windows/native_builds.h"
#else
#include "builds_linux.h"
#endif
#endif
#define NBUILDS (sizeof BUILDS / sizeof *BUILDS)
static const struct build *B;   // the running build, once found
#define FN (B->fn)

static uintptr_t base;                 // where Phoenix is loaded
#define at(f) CODE(base + FN[f].addr)
