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
    }, 0x11a3e9b58, 0x11a445cc0, 0x3e8, 0, 0x1b0 - 0x1540, 0x11a10f140, 0xd8 - 0x1540, 0},
};

static const struct { const char *version; struct fn site; } PAGE_NAMES[] = {
    {"2.0.101989", {0x1090c858c, 0x34, 0x3a6bf8435a4a5498}},
};

#define W(x) (x) & 0xff, ((x) >> 8) & 0xff, ((x) >> 16) & 0xff, (uint32_t)(x) >> 24
static const uint8_t ROW_START[16] = {          // sub sp, #0xb0; stp x24, x23; stp x22, x21; stp x20, x19
    W(0xd102c3ff), W(0xa9075ff8), W(0xa90857f6), W(0xa9094ff4)};
static const uint8_t PHX_RENDER_START[16] = {   // stp x28, x27, [sp, #-0x60]!; stp x26, x25; stp x24, x23; stp x22, x21
    W(0xa9ba6ffc), W(0xa90167fa), W(0xa9025ff8), W(0xa90357f6)};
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
#undef W

#else   // Intel Macs: not ported yet (native_mac.c says so and stops)

static const struct build BUILDS[] = {{"none", {{0, 0, 0}}, 0, 0, 0, 0, 0, 0, 0}};
static const struct { const char *version; struct fn site; } PAGE_NAMES[] = {{"none", {0, 0, 0}}};
static const uint8_t ROW_START[16], PHX_RENDER_START[16], PHX_MSG_START[16], PHX_MSG2_START[16],
    MSG_RC_START[16], SVG_RENDER_START[16], NAME_START[16], NAME_VIEW_START[16], LOGIN_FORM_START[16],
    LOGIN_MSG_START[16], QR_COLUMN_START[16];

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
