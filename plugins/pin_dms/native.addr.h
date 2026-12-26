// SPDX-License-Identifier: GPL-3.0-or-later
// PinDMs: Phoenix's DM list. All but the start-only (0x40) functions are checked whole, because the
// plugin relies on what they read and write.

// PD_ORDER   (workspace, app) -> &[u64], the DMs' channel ids in the order they show, in rax:rdx
//            (arm64 x0:x1). A small function reading the ids' entity at workspace + 0xbd8 and its
//            value at +0x268.
// PD_SYNC    (workspace, view, &section, active: bool, changed: bool, nav, cx): the one caller of
//            PD_ROWS, run when the DM list shows (active, section[0] == 0) and `changed` or its
//            scroll state differs. In a table of functions called at the start of every draw of the
//            window; cx is the Context<Workspace>.
// PD_ROWS    (workspace, view, changed, nav, cx): the one loading "dm-spacer" and "dm-empty" that
//            asks PD_ORDER. Gives PD_ITEMS {keys, end, 0, &no DMs, &rows before the DMs, &slots,
//            &row count}. Only checked, for that layout.

// PD_ITEMS   (out Vec, &input): called once, near PD_ROWS' end. PD_ITEM fills the Vec with
//            0x18-byte items {key, 0, height * 4: u32 at +0x10, 0}. The list builds the rows whose
//            items differ. The heights are a first guess: it measures the rows it draws.
// PD_ROW     (out AnyElement, workspace, view, index, &slots, nav, cx): the one loading
//            "dm-top-item" and "dm-item". slots: a Vec's length at +0x10, a flag at +0x18; the DMs
//            start at length + flag + 1.

// PD_REGION  (out AnyElement, view, window, cx): the render of one region of the window
//            (ChromeView). The u8 at view + 0x1358 says which: "rail", "sidebar", "header", "main",
//            "members", "panel", "thread". The hooks above get the workspace's Context; only this
//            one's cx is the view's own.

// The rest is what in_app_notices/native.addr.h has. A Text's colour: preload/native/text_colour.h.

enum {
    PD_ORDER, PD_SYNC, PD_ROWS, PD_ITEMS, PD_ITEM, PD_ROW, PD_REGION,
    PD_DIV_NEW, PD_DIV_INTO_ANY, PD_CHILDREN_PUSH, PD_DIV_FLEX, PD_TEXT_NEW,
    PD_TEXT_INTO_ANY, PD_STYLE_DEBUG, PD_TEXT_DEBUG, PD_NOTIFY, PD_NFN,
    PD_THEME = PD_NFN,   // optional: the theme's colour for titles without one
    PD_OPEN,             // optional: JumpToTop's JT_CHANNEL, so an open chat stays when its group is folded
    PD_WAIT,             // Linux only: redraw.h's tick
};
enum { PD_NDATA };

static const struct native_build PD_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [PD_ORDER]          = {0x11d96ff4, 0xb3, 0x018975482b4b804c},
        [PD_SYNC]           = {0xbe5eba8, 0x370, 0x2e3539a771db484a},
        [PD_ROWS]           = {0xbe6291e, 0xd12, 0x60c71ca37c0a38f3},
        [PD_ITEMS]          = {0xbe674a4, 0xa7, 0xe3fd1693ead3f5d7},
        [PD_ITEM]           = {0xbe2b4ab, 0x18f, 0x706ac813cb86466e},
        [PD_ROW]            = {0xbe63a67, 0xdb2, 0x5a60bc8d5d542247},
        [PD_REGION]         = {0x11e7f6c3, 0x3e0d, 0xb199d30735d53f6a},
        [PD_DIV_NEW]        = {0x1671b3a0, 0x40,  0x1b924889bd0f4e09},
        [PD_DIV_INTO_ANY]   = {0x164f8c70, 0x40,  0x792f79cac22cc95d},
        [PD_CHILDREN_PUSH]  = {0x165bbc20, 0x40,  0x5efcd8ff4eda605d},
        [PD_DIV_FLEX]       = {0x16760120, 0x40,  0x3911233cffb23cf7},
        [PD_TEXT_NEW]       = {0x152490c0, 0x180, 0x55590f5f35e99e17},
        [PD_TEXT_INTO_ANY]  = {0x1571af90, 0x40,  0x087550e31632ce8c},
        [PD_STYLE_DEBUG]    = {0x167487b0, 0xab0, 0xa264eeeee4e02ccc},
        [PD_TEXT_DEBUG]     = {0x16731a90, 0x3e0, 0xef64f6dfb70aa03a},
        [PD_NOTIFY]         = {0x166a2580, 0x40,  0xcdcc3d5dd8ee6ac9},
        [PD_THEME]          = {0x155a4600, 0x40,  0x8fc9f4295fcd0ee7},
        [PD_OPEN]           = {0x11d460d1, 0x40, 0xa606ede7a3daead3},
        [PD_WAIT]           = {0x189ef94a, 0x40,  0x7f5fe6232d446847},
     },
     .start = {
        [PD_ORDER] = START(0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x8d, 0x46, 0x28, 0x8b, 0xb7, 0xd8, 0x0b, 0x00, 0x00),   // push r14; push rbx; sub rsp, 0x18; lea rax, [rsi + 0x28]; mov esi, dword ptr [rdi + 0xbd8]
        [PD_SYNC] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x88, 0x00, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x88
        [PD_ITEMS] = START(0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x20, 0x49, 0x89, 0xf6, 0x48, 0x89, 0xfb),   // push r15; push r14; push rbx; sub rsp, 0x20; mov r14, rsi; mov rbx, rdi
        [PD_ROW] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x0a, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0xab8
        [PD_REGION] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x1000
        [PD_WAIT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp, r15, r14, rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
     }},
    {"2.0.102170",
     .fn = {
        [PD_ORDER]          = {0x11d97334, 0xb3, 0xceb301b735c73987},
        [PD_SYNC]           = {0xbe5eee8, 0x370, 0xd456188d2c094392},
        [PD_ROWS]           = {0xbe62c5e, 0xd12, 0x4e3d22142feb0aec},
        [PD_ITEMS]          = {0xbe677e4, 0xa7, 0x604e2e5075031a71},
        [PD_ITEM]           = {0xbe2b7eb, 0x18f, 0x0f57ab2739ceedff},
        [PD_ROW]            = {0xbe63da7, 0xdb2, 0x0bd2988f839e499c},
        [PD_REGION]         = {0x11e7fa03, 0x3e0d, 0x5f384e7427aa4818},
        [PD_DIV_NEW]        = {0x1671b6e0, 0x40,  0x1b924889bd0f4e09},
        [PD_DIV_INTO_ANY]   = {0x164f8fb0, 0x40,  0x792f79cac22cc95d},
        [PD_CHILDREN_PUSH]  = {0x165bbf60, 0x40,  0x5efcd8ff4eda605d},
        [PD_DIV_FLEX]       = {0x16760460, 0x40,  0xda61070049169708},
        [PD_TEXT_NEW]       = {0x15249400, 0x180, 0xcb8e6179f3f22366},
        [PD_TEXT_INTO_ANY]  = {0x1571b2d0, 0x40,  0x1d5fb18c6034bbfe},
        [PD_STYLE_DEBUG]    = {0x16748af0, 0xab0, 0xd058a45804870bfa},
        [PD_TEXT_DEBUG]     = {0x16731dd0, 0x3e0, 0xd376649656deca7f},
        [PD_NOTIFY]         = {0x166a28c0, 0x40,  0x4baa27acc4c3e513},
        [PD_THEME]          = {0x155a4940, 0x40,  0xcb6af36edca8fdf5},
        [PD_OPEN]           = {0x11d46411, 0x40, 0xbcd456e0c97f0263},
        [PD_WAIT]           = {0x189efe6a, 0x40,  0x8606e28c191b5e47},
     },
     .start = {
        [PD_ORDER] = START(0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x8d, 0x46, 0x28, 0x8b, 0xb7, 0xd8, 0x0b, 0x00, 0x00),   // push r14; push rbx; sub rsp, 0x18; lea rax, [rsi + 0x28]; mov esi, dword ptr [rdi + 0xbd8]
        [PD_SYNC] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x88, 0x00, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x88
        [PD_ITEMS] = START(0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x20, 0x49, 0x89, 0xf6, 0x48, 0x89, 0xfb),   // push r15; push r14; push rbx; sub rsp, 0x20; mov r14, rsi; mov rbx, rdi
        [PD_ROW] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x0a, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0xab8
        [PD_REGION] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x1000
        [PD_WAIT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp, r15, r14, rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
     }},
    {"2.0.102204",
     .fn = {
        [PD_ORDER]          = {0x11d9d674, 0xb3, 0xea61f6ddf1c90ae0},
        [PD_SYNC]           = {0xbe60ea8, 0x370, 0x1ecb8c603973f0fe},
        [PD_ROWS]           = {0xbe64c1e, 0xd12, 0x7b449126ffb97975},
        [PD_ITEMS]          = {0xbe697a4, 0xa7, 0x20aeb5b71dc95a17},
        [PD_ITEM]           = {0xbe2d7ab, 0x18f, 0x5e1f4f9670e5fa90},
        [PD_ROW]            = {0xbe65d67, 0xdb2, 0xdbaead8210a8454e},
        [PD_REGION]         = {0x11e85d43, 0x3e0d, 0xbbe5869a58775c87},
        [PD_DIV_NEW]        = {0x16724d20, 0x40,  0x1b924889bd0f4e09},
        [PD_DIV_INTO_ANY]   = {0x165025f0, 0x40,  0x792f79cac22cc95d},
        [PD_CHILDREN_PUSH]  = {0x165c55a0, 0x40,  0x5efcd8ff4eda605d},
        [PD_DIV_FLEX]       = {0x16769aa0, 0x40,  0xa393f23a3493e445},
        [PD_TEXT_NEW]       = {0x15252a50, 0x180, 0x959ed3a7258fce61},
        [PD_TEXT_INTO_ANY]  = {0x15724920, 0x40,  0xbda7488934f47106},
        [PD_STYLE_DEBUG]    = {0x16752130, 0xab0, 0xa5b7d1799c82c9d4},
        [PD_TEXT_DEBUG]     = {0x1673b410, 0x3e0, 0xd0ac6c431ca891cd},
        [PD_NOTIFY]         = {0x166abf00, 0x40,  0x26239ce9b9833bed},
        [PD_THEME]          = {0x155adf90, 0x40,  0x464b9174d9959dfc},
        [PD_WAIT]           = {0x189f94aa, 0x40,  0xad12dfb8e3576917},
        [PD_OPEN]           = {0x11d4c751, 0x40, 0x464c176bbd392877},
     },
     .start = {
        [PD_ORDER] = START(0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x8d, 0x46, 0x28, 0x8b, 0xb7, 0xd8, 0x0b, 0x00, 0x00),   // push r14; push rbx; sub rsp, 0x18; lea rax, [rsi + 0x28]; mov esi, dword ptr [rdi + 0xbd8]
        [PD_SYNC] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x88, 0x00, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x88
        [PD_ITEMS] = START(0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x20, 0x49, 0x89, 0xf6, 0x48, 0x89, 0xfb),   // push r15; push r14; push rbx; sub rsp, 0x20; mov r14, rsi; mov rbx, rdi
        [PD_ROW] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x0a, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0xab8
        [PD_REGION] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x1000
        [PD_WAIT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp, r15, r14, rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [PD_ORDER]          = {0x8a25fab, 0xbf, 0x9f486cd2a5c6b2f9},
        [PD_SYNC]           = {0x11deb820, 0x31e, 0xb0d77c46b5bc93e2},
        [PD_ROWS]           = {0x15c1367, 0xbc5, 0xd04f348e73acbb72},
        [PD_ITEMS]          = {0x15c4905, 0x96, 0x0936cfc206c0a896},
        [PD_ITEM]           = {0x1594ecd, 0x15f, 0x8b333d36d97b7dd4},
        [PD_ROW]            = {0x15c28ec, 0x8c4, 0x0f79674b34c7b381},
        [PD_REGION]         = {0x8d9a74b, 0x97f, 0x59e99e190bb418cc},
        [PD_DIV_NEW]        = {0xcfd50a0,  0x40,  0x690bb66ef742e316},
        [PD_DIV_INTO_ANY]   = {0xce9e1f0,  0x40,  0x9f04fc745f61021b},
        [PD_CHILDREN_PUSH]  = {0xcf394b0,  0x40,  0x7e69a9ac728349a3},
        [PD_DIV_FLEX]       = {0xcffd720,  0x40,  0xdf49cea621af69cd},
        [PD_TEXT_NEW]       = {0xb0ee790,  0x159, 0xef9df3ffb8fcd472},
        [PD_TEXT_INTO_ANY]  = {0xb4b53a0,  0x40,  0x9aae3d5c6560257d},
        [PD_STYLE_DEBUG]    = {0xcfefa00,  0xb69, 0xe6d2a37fdbc22747},
        [PD_TEXT_DEBUG]     = {0xcfe0970,  0x41c, 0x5708677ee91f8b90},
        [PD_NOTIFY]         = {0xb929330,  0x40,  0x8e002300204e6eb8},
        [PD_THEME]          = {0xb6d8f80,  0x40,  0xefc8c75ac6525d97},
        [PD_OPEN]           = {0x89bd132, 0x40, 0xcffd14ca4c883515},
     },
     .start = {
        [PD_ORDER] = START(0x56, 0x57, 0x48, 0x83, 0xec, 0x48, 0x48, 0x8d, 0x42, 0x28, 0x8b, 0x91, 0xd8, 0x0b, 0x00, 0x00),   // push rsi; push rdi; sub rsp, 0x48; lea rax, [rdx + 0x28]; mov edx, dword ptr [rcx + 0xbd8]
        [PD_SYNC] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x00, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; sub rsp, 0xb8
        [PD_ITEMS] = START(0x55, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x48, 0x48, 0x8d, 0x6c, 0x24, 0x40, 0x48, 0xc7, 0x45, 0x00, 0xfe, 0xff, 0xff, 0xff),   // push rbp; push rsi; push rdi; push rbx; sub rsp, 0x48; lea rbp, [rsp + 0x40]; mov qword ptr [rbp], 0xfffffffffffffffe
        [PD_ROW] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x98, 0x0a, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; sub rsp, 0xa98
        [PD_REGION] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x04, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; sub rsp, 0x408
     }},
    {"2.0.102170",
     .fn = {
        [PD_ORDER]          = {0x8a25fab, 0xbf, 0x875d4a161d1327fd},
        [PD_SYNC]           = {0x11df10d0, 0x31e, 0xcba2003100ce2d1d},
        [PD_ROWS]           = {0x15c1367, 0xbc5, 0xcf48262b20793dff},
        [PD_ITEMS]          = {0x15c4905, 0x96, 0xe5f1ee832f977fee},
        [PD_ITEM]           = {0x1594ecd, 0x15f, 0x45f0f6f0622af8ce},
        [PD_ROW]            = {0x15c28ec, 0x8c4, 0x7d22940a5613d440},
        [PD_REGION]         = {0x8d9a74b, 0x97f, 0x555e2fc8352f98bf},
        [PD_DIV_NEW]        = {0xcfd6e10,  0x40,  0xfe8912e3a5fcc855},
        [PD_DIV_INTO_ANY]   = {0xce9ff60,  0x40,  0x58adea3311d657ed},
        [PD_CHILDREN_PUSH]  = {0xcf3b220,  0x40,  0x7e69a9ac728349a3},
        [PD_DIV_FLEX]       = {0xcfff490,  0x40,  0xdf49cea621af69cd},
        [PD_TEXT_NEW]       = {0xb0ee790,  0x159, 0x617700eb9decff53},
        [PD_TEXT_INTO_ANY]  = {0xb4b53a0,  0x40,  0xb79bd9113c04f9b5},
        [PD_STYLE_DEBUG]    = {0xcff1770,  0xb69, 0xd468e4f7265dcfe5},
        [PD_TEXT_DEBUG]     = {0xcfe26e0,  0x41c, 0xf95632f9cfc82d68},
        [PD_NOTIFY]         = {0xb929330,  0x40,  0x8e002300204e6eb8},
        [PD_THEME]          = {0xb6d8f80,  0x40,  0xefc8c75ac6525d97},
        [PD_OPEN]           = {0x89bd132, 0x40, 0x671bd5bb4c7d3f5e},
     },
     .start = {
        [PD_ORDER] = START(0x56, 0x57, 0x48, 0x83, 0xec, 0x48, 0x48, 0x8d, 0x42, 0x28, 0x8b, 0x91, 0xd8, 0x0b, 0x00, 0x00),   // push rsi; push rdi; sub rsp, 0x48; lea rax, [rdx + 0x28]; mov edx, dword ptr [rcx + 0xbd8]
        [PD_SYNC] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x00, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; sub rsp, 0xb8
        [PD_ITEMS] = START(0x55, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x48, 0x48, 0x8d, 0x6c, 0x24, 0x40, 0x48, 0xc7, 0x45, 0x00, 0xfe, 0xff, 0xff, 0xff),
        [PD_ROW] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x98, 0x0a, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; sub rsp, 0xa98
        [PD_REGION] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x04, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; sub rsp, 0x408
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [PD_ORDER]          = {0x106fd1b90, 0xd4, 0xfd13d0b1ee66aa4f},
        [PD_SYNC]           = {0x100fd022c, 0x3c0, 0xfdfba9c9728bbf6e},
        [PD_ROWS]           = {0x100fac1d8, 0xa08, 0xa9833f2b7a4c5147},
        [PD_ITEMS]          = {0x100fae46c, 0x98, 0xe88f1501955298a5},
        [PD_ITEM]           = {0x100f8c724, 0x110, 0xbf73fe4f57075b2f},
        [PD_ROW]            = {0x100fad050, 0x724, 0x1dd5a1f866ec3c69},
        [PD_REGION]         = {0x1072797d4, 0x3394, 0xa769fdeaedd0f082},
        [PD_DIV_NEW]        = {0x10ab67214, 0x150, 0xc28c3c2b97b86837},
        [PD_DIV_INTO_ANY]   = {0x10aa696f4, 0x40,  0xa76d47ec193076ed},
        [PD_CHILDREN_PUSH]  = {0x10aae4288, 0x40,  0x32f4104fabdccfa0},
        [PD_DIV_FLEX]       = {0x10ab831f0, 0x68,  0x510918837348869d},
        [PD_TEXT_NEW]       = {0x109fafbf8, 0x134, 0x544e16941d994b9b},
        [PD_TEXT_INTO_ANY]  = {0x10a2536a4, 0x40,  0x3788fdf466798796},
        [PD_STYLE_DEBUG]    = {0x10aa3e2fc, 0xa20, 0x775777af65181cea},
        [PD_TEXT_DEBUG]     = {0x10aa33270, 0x3dc, 0x9dc0a454155beac7},
        [PD_NOTIFY]         = {0x10a9e8e0c, 0x40,  0x52321b65838ca427},
        [PD_THEME]          = {0x10a182034, 0x40,  0xb2ee76f4536da967},
        [PD_OPEN]           = {0x106f96b48, 0x40, 0x91b4cd1cb05d5e3f},
     },
     .start = {
        [PD_ORDER] = START(A64(0xd100c3ff), A64(0xa9014ff4), A64(0xa9027bfd), A64(0x910083fd)),   // sub sp, sp, #0x30; stp x20, x19, [sp, #0x10]; stp x29, x30, [sp, #0x20]; add x29, sp, #0x20
        [PD_SYNC] = START(A64(0xd102c3ff), A64(0xa90667fa), A64(0xa9075ff8), A64(0xa90857f6)),   // sub sp, sp, #0xb0; stp x26, x25, [sp, #0x60]; stp x24, x23, [sp, #0x70]; stp x22, x21, [sp, #0x80]
        [PD_ITEMS] = START(A64(0xd10103ff), A64(0xa9024ff4), A64(0xa9037bfd), A64(0x9100c3fd)),   // sub sp, sp, #0x40; stp x20, x19, [sp, #0x20]; stp x29, x30, [sp, #0x30]; add x29, sp, #0x30
        [PD_ROW] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27, [sp, #0x10]; stp x26, x25, [sp, #0x20]; stp x24, x23, [sp, #0x30]
        [PD_REGION] = START(A64(0x6db82beb), A64(0x6d0123e9), A64(0xa9026ffc), A64(0xa90367fa)),   // stp d11, d10, [sp, #-0x80]!; stp d9, d8, [sp, #0x10]; stp x28, x27, [sp, #0x20]; stp x26, x25, [sp, #0x30]
     }},
    {"2.0.102170",
     .fn = {
        [PD_ORDER]          = {0x106fd1b90, 0xd4, 0xefa248ae0e739d78},
        [PD_SYNC]           = {0x100fd022c, 0x3c0, 0x95b644b67323f4ff},
        [PD_ROWS]           = {0x100fac1d8, 0xa08, 0x786102aaab95a849},
        [PD_ITEMS]          = {0x100fae46c, 0x98, 0xe4bb356c4b71de30},
        [PD_ITEM]           = {0x100f8c724, 0x110, 0x200d42849a27c2f2},
        [PD_ROW]            = {0x100fad050, 0x724, 0xe4d779cf0b498adc},
        [PD_REGION]         = {0x1072797d4, 0x3394, 0x4fe9ecec74b61b98},
        [PD_DIV_NEW]        = {0x10ab67214, 0x150, 0xe7c57fc5e1ceaece},
        [PD_DIV_INTO_ANY]   = {0x10aa696f4, 0x40,  0x48fbfd1dbe0d028d},
        [PD_CHILDREN_PUSH]  = {0x10aae4288, 0x40,  0x32f4104fabdccfa0},
        [PD_DIV_FLEX]       = {0x10ab831f0, 0x68,  0x510918837348869d},
        [PD_TEXT_NEW]       = {0x109fafbf8, 0x134, 0xfe081d1243915a08},
        [PD_TEXT_INTO_ANY]  = {0x10a2536a4, 0x40,  0xb03a143ae556de33},
        [PD_STYLE_DEBUG]    = {0x10aa3e2fc, 0xa20, 0xf579aacef6e596c8},
        [PD_TEXT_DEBUG]     = {0x10aa33270, 0x3dc, 0xca3d5aad618c4aa7},
        [PD_NOTIFY]         = {0x10a9e8e0c, 0x40,  0x52321b65838ca427},
        [PD_THEME]          = {0x10a182034, 0x40,  0xffabe069c4edc3b7},
        [PD_OPEN]           = {0x106f96b48, 0x40, 0x91b4cd1cb05d5e3f},
     },
     .start = {
        [PD_ORDER] = START(A64(0xd100c3ff), A64(0xa9014ff4), A64(0xa9027bfd), A64(0x910083fd)),   // sub sp, sp, #0x30; stp x20, x19, [sp, #0x10]; stp x29, x30, [sp, #0x20]; add x29, sp, #0x20
        [PD_SYNC] = START(A64(0xd102c3ff), A64(0xa90667fa), A64(0xa9075ff8), A64(0xa90857f6)),   // sub sp, sp, #0xb0; stp x26, x25, [sp, #0x60]; stp x24, x23, [sp, #0x70]; stp x22, x21, [sp, #0x80]
        [PD_ITEMS] = START(A64(0xd10103ff), A64(0xa9024ff4), A64(0xa9037bfd), A64(0x9100c3fd)),   // sub sp, sp, #0x40; stp x20, x19, [sp, #0x20]; stp x29, x30, [sp, #0x30]; add x29, sp, #0x30
        [PD_ROW] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27, [sp, #0x10]; stp x26, x25, [sp, #0x20]; stp x24, x23, [sp, #0x30]
        [PD_REGION] = START(A64(0x6db82beb), A64(0x6d0123e9), A64(0xa9026ffc), A64(0xa90367fa)),   // stp d11, d10, [sp, #-0x80]!; stp d9, d8, [sp, #0x10]; stp x28, x27, [sp, #0x20]; stp x26, x25, [sp, #0x30]
     }},
#endif
    {0},
};
