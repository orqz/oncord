// SPDX-License-Identifier: GPL-3.0-or-later
// The macOS (arm64) builds. Each function was found from its Linux twin, by its strings, callers
// and callees (tools/re/macho.py). Fingerprints as on Linux: FNV-1a of `len` bytes.

// Where the Mac code differs:
//   - a big return value goes where x8 says, not the first argument (TRANSLATE, SIDEBAR_ROW)
//   - the svg renderer takes the bytes in two registers, and STR_OF reads the path (native_mac.c)
//   - the icon list is {entries, count} at icon_list itself, not a pointer to it
//   - selected() is reached through a one-instruction stub (0x107c0f708)

#if defined(__aarch64__)

static const struct build BUILDS[] = {
    // 2026-12-19, osx/arm64 full.distro (Discord.app/Contents/MacOS/Discord)
    {"2.0.101989", {
        [TRANSLATE]      = {0x10a19c0d4, 0x5ec, 0xfb34ffb0f10d74b8},
        [RUST_ALLOC]     = {0x105063058, 0x70,  0xd33211794d888c6c},
        [PAGE_SELECTED]  = {0x1090c84c8, 0x10,  0xdb234eb83f0ef993},
        [SIDEBAR_ROW]    = {0x10021feac, 0x40,  0x4b4e97513a410031},  // its start only
        [SIDEBAR_LOGOUT] = {0x1001b40ec, 0x94,  0x536c1774a723e9b5},  // the Log Out step: its frame offsets
        [VEC_GROW]       = {0x100265d7c, 0x30,  0x7ff5d8e726dccf06},
        [PHX_RENDER]     = {0x105ea71f8, 0x40,  0x94d2e580005dbcc2},  // (these: their start only)
        [SIDEBAR_RENDER] = {0x1001b141c, 0x50,  0x81bada185630e8c3},  // keeps the settings state at sp+0xd8
        [NODE_NEW]       = {0x109cec8a0, 0x40,  0x111ed971e538fa15},
        [NODE_ADD]       = {0x105d39c08, 0x40,  0xc912413243726f0f},
        [NODE_FLEX]      = {0x105eab678, 0x40,  0xa7a11b7a0e321028},
        [NODE_COL]       = {0x105eabb00, 0x40,  0x460d54a4c5392ddf},
        [NODE_GAP]       = {0x105ddfc90, 0x40,  0x7a60789b40716d4b},
        [REM]            = {0x10a729540, 0x30,  0xdc21037d150c6c5e},
        [TITLE_TEXT]     = {0x105d92c74, 0x88,  0x02459c620bbf1d2c},
        [DESC_TEXT]      = {0x105d92c00, 0x74,  0xd91b87a2e08e7462},
        [SWITCH_ROW]     = {0x105d95274, 0x40,  0xeb609b669eb12978},
        [SETTING_WRAP]   = {0x105e861b8, 0x40,  0xc7760226a0916b55},
        [GROUP]          = {0x105d9287c, 0xb4,  0x625e8203fc37d31f},  // one of its copies, all alike
        [MSG_RC]         = {0x105e2eba4, 0xac,  0xa7f418f6a2a3edc3},
        [PHX_MSG]        = {0x105de7d7c, 0x6c,  0x5e83dda0e99e05a5},
        [PHX_MSG2]       = {0x105e0ddb4, 0x8c,  0x4ba87b4fa48951ca},
        [SVG_RENDER]     = {0x10ab3a8b0, 0x40,  0x27722345a0155038},
        [STR_OF]         = {0x10ab87f04, 0x3c,  0x3358b26630209de8},
        [THEME]          = {0x10a182034, 0x40,  0xb2ee76f4536da967},
        // device icons (PlatformIndicators)
        [NAME_RENDER]    = {0x1095efd24, 0x40,  0xd92af31eb9c4a941},  // (these: their start only)
        [NAME_VIEW]      = {0x109628f80, 0x40,  0x8668388d40734262},
        [ICON_RENDER]    = {0x10a1224c0, 0x40,  0x60a6c4a7d694b877},
        [CHILDREN_PUSH]  = {0x10aae4288, 0x40,  0x32f4104fabdccfa0},
        [DIV_INTO_ANY]   = {0x10aa696f4, 0x40,  0xa76d47ec193076ed},
        [DIV_NEW]        = {0x10ab67214, 0x150, 0xc28c3c2b97b86837},  // takes no Location here
        [DIV_FLEX]       = {0x10ab831f0, 0x68,  0x510918837348869d},
        [DIV_FLEX_COL]   = {0x10ab835d8, 0x9c,  0x37cce06741905804},
        // CI's showcase (ONCORD_NATIVE_SHOWCASE)
        [LOGIN_FORM]     = {0x106d356f8, 0x40,  0xc81e483fa5fb5903},  // (these: their start only)
        [LOGIN_MSG]      = {0x106de5144, 0x40,  0x70cf5082e4c5b971},
        [QR_COLUMN]      = {0x106d3763c, 0x40,  0xe6d63d62ce0c2594},
        [NODE_FULL]      = {0x106e276f4, 0x70,  0xbf7dbc7ea258db94},
        // WhoReacted (found from Linux's, see below)
        [REACTION_SLOT]  = {0x10235da3c, 0x40,  0x0ed518c823f426a3},  // (these: their start only)
        [PILL_CONTENTS]  = {0x1066a2194, 0x40,  0xb86ed338cae6778b},
        [NODE_IMAGE]     = {0x109b4d61c, 0x40,  0xd4963ea090367bdb},
        [NODE_PUSH]      = {0x10916a5d4, 0x40,  0x1340cddc43c5cd15},
        [NODE_MARGIN_LEFT]={0x105ddf924, 0x40,  0x809aa2cd21812299},
        [CURRENT_VIEW]   = {0x10aa0160c, 0x18,  0x2cf2b9f06475a2b9},  // as quick_reply's QR_VIEW
        // QuickCSS: as on Linux
        [SYNC_THEMES]    = {0x109f20188, 0x40,  0x9ab434b2be8c1aa1},
        [REFRESH]        = {0x10a9e6d94, 0x40,  0x84420408e68a9ae5},
        [PAGE_SCROLL]    = {0x1001170e8, 0x40,  0xc87a845ab66de6bd},   // as on Linux
        [PAINT_QUAD]     = {0x10a9fc780, 0x40,  0x00d52984cfceb940},
        // the page's look (all or none, see have_looks()): found from Linux's, see below
        [TEXT_STYLE]     = {0x105eabd60, 0x40,  0x6f86b6bad106c8f8},  // (these: their start only)
        [TEXT_COLOR]     = {0x105eabcb0, 0x40,  0x7790f9de78de29fc},
        [TEXT_SET]       = {0x105d39fcc, 0x40,  0x9f74ed5e191cafef},
        [DIVIDER]        = {0x105d91e7c, 0x40,  0x5647eeb84904c8e5},
        [BG]             = {0x105eabf9c, 0x40,  0x7dd7e62397af5f44},
        [BORDER_1]       = {0x105eabaac, 0x40,  0xeb9c41ecac52aafa},
        [BORDER_COLOR]   = {0x105eabd08, 0x40,  0x56fe16e41693f637},
        [ROUNDED]        = {0x105de0054, 0x40,  0x4fabb62347652032},
        [PAD]            = {0x105ddf794, 0x40,  0x20ffe05c6b2c6e6e},
        [SIZE]           = {0x105ddfdb0, 0x40,  0x664331f56fbfb302},
        [FLEX_WRAP]      = {0x105eabc0c, 0x40,  0x61a396a0de4b5679},
        [ITEMS_CENTER]   = {0x105eab308, 0x40,  0xc4050beb7ce6bbaf},
        [ITEMS_START]    = {0x105eab268, 0x40,  0xd7d52b9668c81647},
        [FLEX_1]         = {0x105eab6c8, 0x40,  0x3e61f5094bb4f0f5},
        [FLEX_NONE]      = {0x105eabb9c, 0x40,  0x66a786049083d624},
        [BUTTON_NEW]     = {0x105d2cd9c, 0x40,  0x1b2aa0a124985696},  // out in x8
        [BUTTON_CLICK]   = {0x105e1e7a0, 0x40,  0x821c4b155b93a458},  // out in x8
        [BUTTON_RENDER]  = {0x109c994c0, 0x40,  0xe5da6c322012ba1a},
        [NODE_ID]        = {0x105d3860c, 0x40,  0xc999dd81f1a3ab38},
        [MIN_W]          = {0x105de0398, 0x40,  0x533459c10d0893d4},
        [OVERFLOW_HIDDEN]= {0x105eab5cc, 0x40,  0x3d2ff742eb1eb677},
        [JUSTIFY_CENTER] = {0x105eab52c, 0x40,  0xc7b0a5fa9d109f2b},
        [SVG_NEW_STR]    = {0x109b4d304, 0x40,  0xcdffc9b2bb645395},  // out in x8
        [FLEX_ROW]       = {0x105eac39c, 0x40,  0xb16bda1181ad6fb8},
        [SVG_CHILD]      = {0x109a5a9a4, 0x40,  0x235aab0e47e5e295},
        [APP_NOTIFY]     = {0x10a9e8e0c, 0x40,  0x52321b65838ca427},  // as in_app_notices.addr.h's
        // the Plugins search box (the sign-in form's email field)
        [INPUT_NEW]      = {0x106d8bf98, 0x40,  0x676ee2806352b57b},  // out in x8
        [INPUT_RENDER]   = {0x106e069a0, 0x40,  0x4d3077af4529ea97},  // out in x8
        [INPUT_NODE]     = {0x106dc4074, 0x40,  0x29feddb0203ae964},
    }, 0x11a3e9b58, 0x11a445cc0, 0x3e8, 0x1b0 - 0x1540, 0x11a10f140, 0xd8 - 0x1540, 0x11a19cca0,
       0x119ff8ff8, 752, 0x3c910ae453de414f,   // QuickCSS: the colour tokens' names (the same 752 as Linux, Windows)
       0x11a990508},   // and the built-in themes: what the only `n * 0xc28` lookups index
    {"2.0.102170", {
        [TRANSLATE]      = {0x10a19c0d4, 0x5ec, 0x40a9764f44c3ecde},
        [RUST_ALLOC]     = {0x105063058, 0x70,  0x4b093a0992eee73d},
        [PAGE_SELECTED]  = {0x1090c84c8, 0x10,  0xdb234eb83f0ef993},
        [SIDEBAR_ROW]    = {0x10021feac, 0x40,  0x4b4e97513a410031},  // its start only
        [SIDEBAR_LOGOUT] = {0x1001b40ec, 0x94,  0x7a2a5fcbd17ff66a},  // the Log Out step: its frame offsets
        [VEC_GROW]       = {0x100265d7c, 0x30,  0x2f219142c0995753},
        [PHX_RENDER]     = {0x105ea71f8, 0x40,  0x94d2e580005dbcc2},  // (these: their start only)
        [SIDEBAR_RENDER] = {0x1001b141c, 0x50,  0x81bada185630e8c3},  // keeps the settings state at sp+0xd8
        [NODE_NEW]       = {0x109cec8a0, 0x40,  0x111ed971e538fa15},
        [NODE_ADD]       = {0x105d39c08, 0x40,  0xc912413243726f0f},
        [NODE_FLEX]      = {0x105eab678, 0x40,  0xa7a11b7a0e321028},
        [NODE_COL]       = {0x105eabb00, 0x40,  0x460d54a4c5392ddf},
        [NODE_GAP]       = {0x105ddfc90, 0x40,  0x7a60789b40716d4b},
        [REM]            = {0x10a729540, 0x30,  0x4c31a413ff0b5bbe},
        [TITLE_TEXT]     = {0x105d92c74, 0x88,  0xd845437025c22afb},
        [DESC_TEXT]      = {0x105d92c00, 0x74,  0xeae546e46223c214},
        [SWITCH_ROW]     = {0x105d95274, 0x40,  0xeb609b669eb12978},
        [SETTING_WRAP]   = {0x105e861b8, 0x40,  0xfeb714ef49160f05},
        [GROUP]          = {0x105d9287c, 0xb4,  0xbfb75c1f4c72abf5},  // one of its copies, all alike
        [MSG_RC]         = {0x105e2eba4, 0xac,  0x00876dc03f20aa3a},
        [PHX_MSG]        = {0x105de7d7c, 0x6c,  0x5e83dda0e99e05a5},
        [PHX_MSG2]       = {0x105e0ddb4, 0x8c,  0x2539afd4539e2b80},
        [SVG_RENDER]     = {0x10ab3a8b0, 0x40,  0x27722345a0155038},
        [STR_OF]         = {0x10ab87f04, 0x3c,  0x3358b26630209de8},
        [THEME]          = {0x10a182034, 0x40,  0xffabe069c4edc3b7},
        // device icons (PlatformIndicators)
        [NAME_RENDER]    = {0x1095efd24, 0x40,  0xd92af31eb9c4a941},  // (these: their start only)
        [NAME_VIEW]      = {0x109628f80, 0x40,  0x8668388d40734262},
        [ICON_RENDER]    = {0x10a1224c0, 0x40,  0x60a6c4a7d694b877},
        [CHILDREN_PUSH]  = {0x10aae4288, 0x40,  0x32f4104fabdccfa0},
        [DIV_INTO_ANY]   = {0x10aa696f4, 0x40,  0x48fbfd1dbe0d028d},
        [DIV_NEW]        = {0x10ab67214, 0x150, 0xe7c57fc5e1ceaece},  // takes no Location here
        [DIV_FLEX]       = {0x10ab831f0, 0x68,  0x510918837348869d},
        [DIV_FLEX_COL]   = {0x10ab835d8, 0x9c,  0x97224c40b65a6a66},
        // CI's showcase (ONCORD_NATIVE_SHOWCASE)
        [LOGIN_FORM]     = {0x106d356f8, 0x40,  0xc81e283fa5fb22a3},  // (these: their start only)
        [LOGIN_MSG]      = {0x106de5144, 0x40,  0xc019d4400c4afa93},
        [QR_COLUMN]      = {0x106d3763c, 0x40,  0x4fefe4c6ca836b44},
        [NODE_FULL]      = {0x106e276f4, 0x70,  0xe7cb3e58697515d6},
        // WhoReacted (found from Linux's, see below)
        [REACTION_SLOT]  = {0x10235da3c, 0x40,  0x0ed518c823f426a3},  // (these: their start only)
        [PILL_CONTENTS]  = {0x1066a2194, 0x40,  0xb86ed338cae6778b},
        [NODE_IMAGE]     = {0x109b4d61c, 0x40,  0xd4963ea090367bdb},
        [NODE_PUSH]      = {0x10916a5d4, 0x40,  0x1340cddc43c5cd15},
        [NODE_MARGIN_LEFT]={0x105ddf924, 0x40,  0x809aa2cd21812299},
        [CURRENT_VIEW]   = {0x10aa0160c, 0x18,  0x2cf2b9f06475a2b9},  // as quick_reply's QR_VIEW
        // QuickCSS: as on Linux
        [SYNC_THEMES]    = {0x109f20188, 0x40,  0x077e00f13f3913f1},
        [REFRESH]        = {0x10a9e6d94, 0x40,  0x21bf2f190b3deee6},
        [PAGE_SCROLL]    = {0x1001170e8, 0x40,  0xc87aa45ab66e1d1d},   // as on Linux
        [PAINT_QUAD]     = {0x10a9fc780, 0x40,  0x00d52984cfceb940},
        // the page's look (all or none, see have_looks()): found from Linux's, see below
        [TEXT_STYLE]     = {0x105eabd60, 0x40,  0x6f86b6bad106c8f8},  // (these: their start only)
        [TEXT_COLOR]     = {0x105eabcb0, 0x40,  0x7790f9de78de29fc},
        [TEXT_SET]       = {0x105d39fcc, 0x40,  0x9f74ed5e191cafef},
        [DIVIDER]        = {0x105d91e7c, 0x40,  0x5de6cf4c47e9002c},
        [BG]             = {0x105eabf9c, 0x40,  0x7dd7e62397af5f44},
        [BORDER_1]       = {0x105eabaac, 0x40,  0xeb9c41ecac52aafa},
        [BORDER_COLOR]   = {0x105eabd08, 0x40,  0x56fe16e41693f637},
        [ROUNDED]        = {0x105de0054, 0x40,  0x4fabb62347652032},
        [PAD]            = {0x105ddf794, 0x40,  0x20ffe05c6b2c6e6e},
        [SIZE]           = {0x105ddfdb0, 0x40,  0x664331f56fbfb302},
        [FLEX_WRAP]      = {0x105eabc0c, 0x40,  0x61a396a0de4b5679},
        [ITEMS_CENTER]   = {0x105eab308, 0x40,  0xc4050beb7ce6bbaf},
        [ITEMS_START]    = {0x105eab268, 0x40,  0xd7d52b9668c81647},
        [FLEX_1]         = {0x105eab6c8, 0x40,  0x3e61f5094bb4f0f5},
        [FLEX_NONE]      = {0x105eabb9c, 0x40,  0x66a786049083d624},
        [BUTTON_NEW]     = {0x105d2cd9c, 0x40,  0x1b2aa0a124985696},  // out in x8
        [BUTTON_CLICK]   = {0x105e1e7a0, 0x40,  0xc54e89616cd26171},  // out in x8
        [BUTTON_RENDER]  = {0x109c994c0, 0x40,  0xe5da6c322012ba1a},
        [NODE_ID]        = {0x105d3860c, 0x40,  0xc999dd81f1a3ab38},
        [MIN_W]          = {0x105de0398, 0x40,  0x533459c10d0893d4},
        [OVERFLOW_HIDDEN]= {0x105eab5cc, 0x40,  0x3d2ff742eb1eb677},
        [JUSTIFY_CENTER] = {0x105eab52c, 0x40,  0xc7b0a5fa9d109f2b},
        [SVG_NEW_STR]    = {0x109b4d304, 0x40,  0xcdffc9b2bb645395},  // out in x8
        [FLEX_ROW]       = {0x105eac39c, 0x40,  0xb16bda1181ad6fb8},
        [SVG_CHILD]      = {0x109a5a9a4, 0x40,  0x235aab0e47e5e295},
        [APP_NOTIFY]     = {0x10a9e8e0c, 0x40,  0x52321b65838ca427},  // as in_app_notices.addr.h's
        // the Plugins search box (the sign-in form's email field)
        [INPUT_NEW]      = {0x106d8bf98, 0x40,  0x676ee2806352b57b},  // out in x8
        [INPUT_RENDER]   = {0x106e069a0, 0x40,  0x4d3077af4529ea97},  // out in x8
        [INPUT_NODE]     = {0x106dc4074, 0x40,  0x6f48b084751aa2f1},
    }, 0x11a3e9b58, 0x11a445cc0, 0x3e8, 0x1b0 - 0x1540, 0x11a10f140, 0xd8 - 0x1540, 0x11a19cca0,
       0x119ff8ff8, 752, 0x3c910ae453de414f,   // QuickCSS: the colour tokens' names (the same 752 as Linux, Windows)
       0x11a994508},
};

// WhoReacted, found as on Linux:
//   REACTION_SLOT     the one function using burst.rs's Locations 912:9 and 913:13; out in x8, then
//                     (&{Rc<dyn Fn>, ..}, window, cx), the Rc's closure at +0x18/+0x20
//   PILL_CONTENTS     the only one reading [x1+0x2d0] -> byte +0x114 and [x1+0x2d8] and copying
//                     0x168-byte parts; one caller, which is the call of PILL_CLOSURES
//                     (who_reacted/native.c)
//   NODE_IMAGE        the image leaf's constructor: out x8, url x0, side s0, round w1 (stores +0x68
//                     url, +0x88/+0x8c side, +0x99 round)
//   NODE_PUSH         (node, &leaf) -> node, Rc's the 0xa8-byte leaf as variant 7
//   NODE_MARGIN_LEFT  the style setter writing only +0x230
#define HAVE_REACTION_SLOT_START

// The page's look. The style setters borrow the node's style (0x105e987a0) and write what Linux's
// write:
//   PAD 0x198/0x1a0/0x1a8/0x1b0, SIZE 0x1e8/0x1f0, MIN_W 0x1f8 (f32 in s0), ROUNDED 0x130..0x14c,
//   BORDER_1 {0, 1.0} at 0x110..0x128, FLEX_WRAP 0x276 = 1, ITEMS_CENTER 0x279 = 4, ITEMS_START
//   0x279 = 2, JUSTIFY_CENTER 0x27c = 4, FLEX_ROW 0x278 = 0, OVERFLOW_HIDDEN 0x270 and 0x271 = 2,
//   FLEX_1 0xf0 and 0xf8 = 0x3f80000000000001 and 0x238 = 2, FLEX_NONE 1, 1 and 0x238 = 0xffffffff
//   BG, BORDER_COLOR, TEXT_COLOR: the colour conversion (0x10a728550), then 0x150.., 0x250..,
//   0x88..

// The rest, by where they're called, in Linux's order:
//   TEXT_STYLE, TEXT_COLOR, TEXT_SET        the settings title (TITLE_TEXT)
//   DIVIDER                                 next to TITLE_TEXT, reads the style's +0x1b4
//   BUTTON_*, NODE_ID                       the System page's "system-discord-stats" button (0x260
//                                           bytes, variant at +0x25d, icon at +0x23a)
//   SVG_NEW_STR, SVG_CHILD                  every "....svg" path (out x8, path x0, len w1, size
//                                           s0), then (node, &svg)
//   INPUT_*                                 the sign-in form's email field ("login"; 0x478 bytes,
//                                           id at 0x458, style at 0x470)

// input_msg_vtable: Rust's TypeId is the same on every OS, so it's the type whose type_id returns
// Linux's (0x113513490). Two vtables carry it here; either is the search text. The row: the two
// numbers after the vtable's first word (a pointer).
static const struct { const char *version; struct fn after_drop; } INPUT_MSG_TWINS[] = {
    {"2.0.101989", {0x11a197ea0, 0x10, 0xa0339eff55d6ad4d}},
    {"2.0.102170", {0x11a197ea0, 0x10, 0xa0339eff55d6ad4d}},
    {"2.0.102217", {0x11afcca28, 0x10, 0xa0339eff55d6ad4d}},   // Canary
};
static uintptr_t input_msg_twin(void);   // the running build's (native_mac.c)
#define INPUT_MSG_VTABLE_TWIN input_msg_twin()

// The page-name list's "Phoenix" (rename_page in native_mac.c): adrp/add x9 = text, mov w10 = its
// length, ... movk x2 = the key's hash
static const struct { const char *version; struct fn site; } PAGE_NAMES[] = {
    {"2.0.101989", {0x1090c858c, 0x34, 0x3a6bf8435a4a5498}},
    {"2.0.102170", {0x1090c858c, 0x34, 0x35d6d3ac4639f5f8}},
    {"2.0.102217", {0x1096ffdc0, 0x34, 0x3a869cf5b5fc4964}},   // Canary
};

// The first 4 instructions of each hooked function, which move to a trampoline: no adr, adrp,
// branches or literal loads.
#define W(x) (x) & 0xff, ((x) >> 8) & 0xff, ((x) >> 16) & 0xff, (uint32_t)(x) >> 24
static const uint8_t ROW_START[16] = {          // sub sp, #0xb0; stp x24, x23; stp x22, x21; stp x20, x19
    W(0xd102c3ff), W(0xa9075ff8), W(0xa90857f6), W(0xa9094ff4)};
static const uint8_t SIDEBAR_START[16] = {      // stp d15, d14, [sp, #-0xa0]!; stp d13, d12; stp d11, d10; stp d9, d8
    W(0x6db63bef), W(0x6d0133ed), W(0x6d022beb), W(0x6d0323e9)};
static const uint8_t PHX_RENDER_START[16] = {   // stp x28, x27, [sp, #-0x60]!; stp x26, x25; stp x24, x23; stp x22, x21
    W(0xa9ba6ffc), W(0xa90167fa), W(0xa9025ff8), W(0xa90357f6)};
static const uint8_t PAGE_SCROLL_START[16] = {  // sub sp, #0x60; stp x24, x23; stp x22, x21; stp x20, x19
    W(0xd10183ff), W(0xa9025ff8), W(0xa90357f6), W(0xa9044ff4)};
static const uint8_t PHX_MSG_START[16] = {      // sub sp, #0x50; stp x22, x21; stp x20, x19; stp x29, x30
    W(0xd10143ff), W(0xa90257f6), W(0xa9034ff4), W(0xa9047bfd)};
static const uint8_t PHX_MSG2_START[16] = {     // the same
    W(0xd10143ff), W(0xa90257f6), W(0xa9034ff4), W(0xa9047bfd)};
static const uint8_t MSG_RC_START[16] = {       // sub sp, #0x70; stp x20, x19; stp x29, x30; add x29, sp, #0x60
    W(0xd101c3ff), W(0xa9054ff4), W(0xa9067bfd), W(0x910183fd)};
static const uint8_t SVG_RENDER_START[16] = {   // sub sp, #0x60; stp x24, x23; stp x22, x21; stp x20, x19
    W(0xd10183ff), W(0xa9025ff8), W(0xa90357f6), W(0xa9044ff4)};
static const uint8_t NAME_START[16] = {         // stp d15, d14, [sp, #-0xa0]!; stp d13, d12; stp d11, d10; stp d9, d8
    W(0x6db63bef), W(0x6d0133ed), W(0x6d022beb), W(0x6d0323e9)};
static const uint8_t NAME_VIEW_START[16] = {    // sub sp, #0xc0; stp x28, x27; stp x26, x25; stp x24, x23
    W(0xd10303ff), W(0xa9066ffc), W(0xa90767fa), W(0xa9085ff8)};
static const uint8_t LOGIN_FORM_START[16] = {   // stp x28, x27, [sp, #-0x60]!; stp x26, x25; stp x24, x23; stp x22, x21
    W(0xa9ba6ffc), W(0xa90167fa), W(0xa9025ff8), W(0xa90357f6)};
static const uint8_t LOGIN_MSG_START[16] = {    // sub sp, #0x80; stp x22, x21; stp x20, x19; stp x29, x30
    W(0xd10203ff), W(0xa90557f6), W(0xa9064ff4), W(0xa9077bfd)};
static const uint8_t QR_COLUMN_START[16] = {    // stp d11, d10, [sp, #-0x80]!; stp d9, d8; stp x28, x27; stp x26, x25
    W(0x6db82beb), W(0x6d0123e9), W(0xa9026ffc), W(0xa90367fa)};
static const uint8_t REACTION_SLOT_START[16] = { // stp x22, x21, [sp, #-0x30]!; stp x20, x19; stp x29, x30; add x29, sp, #0x20
    W(0xa9bd57f6), W(0xa9014ff4), W(0xa9027bfd), W(0x910083fd)};
static const uint8_t PILL_CONTENTS_START[16] = { // sub sp, #0x1b0; stp x28, x27; stp x22, x21; stp x20, x19
    W(0xd106c3ff), W(0xa9176ffc), W(0xa91857f6), W(0xa9194ff4)};
// Gradients: PAINT_QUAD's first bytes, and where a Window has its size (what it clips to when there is no other mask)
#define HAVE_PAINT_QUAD_START
#define WINDOW_SIZE 0x3c20
static const uint8_t PAINT_QUAD_START[16] = {  // stp d15, d14, [sp, #-0x90]!; stp d13, d12; stp d11, d10; stp d9, d8
    W(0x6db73bef), W(0x6d0133ed), W(0x6d022beb), W(0x6d0323e9)};
// THEME (cx: x0) -> theme (x0): its first 4 instructions move as they are
#define HAVE_THEME_START
static const uint8_t THEME_START[16] = {        // sub sp, #0x90; stp d9, d8; stp x26, x25; stp x24, x23
    W(0xd10243ff), W(0x6d0323e9), W(0xa90467fa), W(0xa9055ff8)};
#undef W

// WhoReacted: the slot returns its Div through x8, so its stub hands that over as slot_hook's `out`
void oncord_slot_thunk(void);
#define SLOT_DETOUR oncord_slot_thunk

#else   // Intel Macs: not ported yet (native_mac.c says so and stops)

static const struct build BUILDS[] = {{"none", {{0, 0, 0}}, 0, 0, 0, 0, 0, 0}};
static const struct { const char *version; struct fn site; } PAGE_NAMES[] = {{"none", {0, 0, 0}}};
static const uint8_t ROW_START[16], PHX_RENDER_START[16], PHX_MSG_START[16], PHX_MSG2_START[16],
    MSG_RC_START[16], SVG_RENDER_START[16], NAME_START[16], NAME_VIEW_START[16], LOGIN_FORM_START[16],
    LOGIN_MSG_START[16], QR_COLUMN_START[16], SIDEBAR_START[16], PAGE_SCROLL_START[16];

#endif

// arm64 stubs in native_mac.c: they run oncord's code, then Phoenix's with every register as it was
void oncord_row_thunk(void), oncord_svg_thunk(void);
__attribute__((visibility("hidden"))) uintptr_t oncord_row_tramp, oncord_svg_tramp;
#define ROW_DETOUR oncord_row_thunk
#define SVG_DETOUR oncord_svg_thunk
static void *orig_svg_render;

// Device icons: DisplayName's render returns its element through x8, which its stub hands over as
// the first argument. The element around it gets a stub like the row's.
void oncord_name_thunk(void), oncord_name_view_thunk(void);
__attribute__((visibility("hidden"))) uintptr_t oncord_name_view_tramp;
#define NAME_DETOUR oncord_name_thunk
#define NAME_VIEW_DETOUR oncord_name_view_thunk

// Calls a Phoenix function that returns its value through x8: `out` goes there, the rest (7 at most) in x0...
void *oncord_sret(void *out, const void *fn, const void *a, const void *b, const void *c, const void *d,
                  const void *e, const void *f, const void *g);
#define SRET_ARGS(a, b, c, d, e, f, g, ...) (const void *)(uintptr_t)(a), (const void *)(uintptr_t)(b), \
    (const void *)(uintptr_t)(c), (const void *)(uintptr_t)(d), (const void *)(uintptr_t)(e), \
    (const void *)(uintptr_t)(f), (const void *)(uintptr_t)(g)
#define SRET_COUNT(_1, _2, _3, _4, _5, _6, _7, _8, _9, _10, _11, _12, n, ...) n
// More than 7 don't compile, instead of getting lost on the way
#define CALL_OUT(f, out, ...) ((void)sizeof(struct { \
    int _; \
    _Static_assert(SRET_COUNT(__VA_ARGS__, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 0) <= 7, "oncord_sret passes 7 arguments"); \
}), oncord_sret((out), RAW((void *)(f)), SRET_ARGS(__VA_ARGS__, 0, 0, 0, 0, 0, 0, 0)))
