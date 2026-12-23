// SPDX-License-Identifier: GPL-3.0-or-later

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
};

#define HAVE_REACTION_SLOT_START

static const struct { const char *version; struct fn after_drop; } INPUT_MSG_TWINS[] = {
    {"2.0.101989", {0x11a197ea0, 0x10, 0xa0339eff55d6ad4d}},
};
static uintptr_t input_msg_twin(void);   // the running build's (native_mac.c)
#define INPUT_MSG_VTABLE_TWIN input_msg_twin()

static const struct { const char *version; struct fn site; } PAGE_NAMES[] = {
    {"2.0.101989", {0x1090c858c, 0x34, 0x3a6bf8435a4a5498}},
};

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
#define HAVE_THEME_START
static const uint8_t THEME_START[16] = {        // sub sp, #0x90; stp d9, d8; stp x26, x25; stp x24, x23
    W(0xd10243ff), W(0x6d0323e9), W(0xa90467fa), W(0xa9055ff8)};
#undef W

void oncord_slot_thunk(void);
#define SLOT_DETOUR oncord_slot_thunk

#else   // Intel Macs: not ported yet (native_mac.c says so and stops)

static const struct build BUILDS[] = {{"none", {{0, 0, 0}}, 0, 0, 0, 0, 0, 0}};
static const struct { const char *version; struct fn site; } PAGE_NAMES[] = {{"none", {0, 0, 0}}};
static const uint8_t ROW_START[16], PHX_RENDER_START[16], PHX_MSG_START[16], PHX_MSG2_START[16],
    MSG_RC_START[16], SVG_RENDER_START[16], NAME_START[16], NAME_VIEW_START[16], LOGIN_FORM_START[16],
    LOGIN_MSG_START[16], QR_COLUMN_START[16], SIDEBAR_START[16], PAGE_SCROLL_START[16];

#endif

void oncord_row_thunk(void), oncord_svg_thunk(void);
__attribute__((visibility("hidden"))) uintptr_t oncord_row_tramp, oncord_svg_tramp;
#define ROW_DETOUR oncord_row_thunk
#define SVG_DETOUR oncord_svg_thunk
static void *orig_svg_render;

void oncord_name_thunk(void), oncord_name_view_thunk(void);
__attribute__((visibility("hidden"))) uintptr_t oncord_name_view_tramp;
#define NAME_DETOUR oncord_name_thunk
#define NAME_VIEW_DETOUR oncord_name_view_thunk

void *oncord_sret(void *out, const void *fn, const void *a, const void *b, const void *c, const void *d,
                  const void *e);
#define SRET_ARGS(a, b, c, d, e, ...) (const void *)(uintptr_t)(a), (const void *)(uintptr_t)(b), \
    (const void *)(uintptr_t)(c), (const void *)(uintptr_t)(d), (const void *)(uintptr_t)(e)
#define CALL_OUT(f, out, ...) oncord_sret((out), RAW((void *)(f)), SRET_ARGS(__VA_ARGS__, 0, 0, 0, 0, 0))
