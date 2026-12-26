// SPDX-License-Identifier: GPL-3.0-or-later
// The Linux builds: each function's vaddr, length checked and the fnv1a of those bytes.
// Read by tests/check_native.py.
static const struct build BUILDS[] = {
    // 2026-12-19. oncord's page takes the Phoenix page's place (PHX_RENDER).
    {"2.0.101989", {
        [TRANSLATE]      = {0x155fd5a0, 0x760, 0xe0370be90b16cc3d},
        [RUST_ALLOC]     = {0xfde4146,  0x5f,  0x3bc8d49888e4cbb0},
        [PAGE_SELECTED]  = {0x140027a6, 0xf,   0x768b7bc6c5200803},
        [SIDEBAR_ROW]    = {0xaff8cf4,  0x40,  0x972ed824f29d0b19},  // its start only
        [SIDEBAR_LOGOUT] = {0xb0c9cae,  0xeb,  0x36244999001aa040},
        [VEC_GROW]       = {0xb0ab280,  0x30,  0x483bb05c3795ba85},
        [PHX_RENDER]     = {0x10bd4cf6, 0x40,  0x98808ba711d24532},  // its start only
        [SIDEBAR_RENDER] = {0xb0c60d0,  0x40,  0xe9b002a1d4546251},  // its start only
        [NODE_NEW]       = {0x14fedf60, 0x40,  0xa73426692cefa81d},  // its start only
        [NODE_ADD]       = {0x10946cc5, 0x40,  0x6580787bf9793818},  // (these: their start only)
        [NODE_FLEX]      = {0x10c0bc96, 0x40,  0xd2d2ba5b87412466},
        [NODE_COL]       = {0x10c0c0d9, 0x40,  0x1e0b2c14c2533d9c},
        [NODE_GAP]       = {0x10a5c59c, 0x40,  0x9a5cf9e41bcb1ba2},
        [REM]            = {0x1627e77f, 0x2b,  0xddd3282bdb002c98},
        [TITLE_TEXT]     = {0x109f929b, 0x40,  0x6088ef05c7bbf75e},
        [DESC_TEXT]      = {0x109f922d, 0x40,  0xa933c82b1eeab9b3},
        [SWITCH_ROW]     = {0x109fb98c, 0x40,  0x0e717ebb2df2340a},
        [SETTING_WRAP]   = {0x10b6e3ca, 0x40,  0x53336da9c96105e0},
        [GROUP]          = {0x109f916b, 0x40,  0x1a1f5cae237758ae},
        [MSG_RC]         = {0x10aff2cc, 0x40,  0xfad2a5ac73e5454f},
        [PHX_MSG]        = {0x10a70278, 0x40,  0x550b123f0c4f8f06},
        [PHX_MSG2]       = {0x10ab7ff5, 0x40,  0xf65ad880d24afa6a},
        [SVG_RENDER]     = {0x165ef510, 0x40,  0x828cf6288fe244e4},
        [STR_OF]         = {0x16763ee0, 0x40,  0x0d18841d0bb31dab},
        [DIV_NEW]        = {0x1671b3a0, 0x170, 0x691d678e61e5d84a},
        [DIV_INTO_ANY]   = {0x164f8c70, 0x1d0, 0x64b80954ed59d38c},
        [NAME_RENDER]    = {0x1498cdec, 0x40,  0x446d04cb65ad96f5},  // its start only
        [ICON_RENDER]    = {0x1551af30, 0x40,  0xaaae78584ec9b43a},  // its start only
        [THEME]          = {0x155a4600, 0x40,  0x8fc9f4295fcd0ee7},  // its start only
        [NAME_VIEW]      = {0x14992442, 0x40,  0x59411e6da22fe647},  // its start only
        [CHILDREN_PUSH]  = {0x165bbc20, 0x200, 0xc739c205be01718d},
        [DIV_FLEX]       = {0x16760120, 0x80,  0x6281c94b4c347326},
        [DIV_FLEX_COL]   = {0x16760440, 0x80,  0xe170e055f42753a5},
        [LOGIN_FORM]     = {0x119e424a, 0x40,  0xc35dd3caa749bd7e},  // (these: their start only)
        [LOGIN_MSG]      = {0x119a5358, 0x40,  0x5b1a4a42290aaa0c},
        [NODE_FULL]      = {0x11a601ae, 0x5a,  0x517e093927cc2637},
        [QR_COLUMN]      = {0x119e683d, 0x40,  0xe5cfc3ebe6abb8e8},  // its start only
        [TEXT_STYLE]     = {0x10c0c2ff, 0x40,  0xa77a689bb8f44452},  // (these: their start only)
        [TEXT_COLOR]     = {0x10c0c26f, 0x40,  0x0f237b56acb447a3},
        [TEXT_SET]       = {0x1094708a, 0x40,  0x3f97a8198c2b950d},
        [DIVIDER]        = {0x109f86ef, 0x40,  0xe3f4056b29450bf9},
        [BG]             = {0x10c0c562, 0x40,  0xb4b1c662afa3ed31},
        [BORDER_1]       = {0x10c0c087, 0x40,  0x1d7404cb046bd568},
        [BORDER_COLOR]   = {0x10c0c2b7, 0x40,  0xc1232c7e0b1bfb1a},
        [ROUNDED]        = {0x10a5c934, 0x40,  0x6e3285e40275a9f9},
        [PAD]            = {0x10a5c0e5, 0x40,  0x31e7e9b3325d77d0},
        [SIZE]           = {0x10a5c6ab, 0x40,  0xdfa0552c0c5c42a0},
        [FLEX_WRAP]      = {0x10c0c1d6, 0x40,  0x1589843d168144d6},
        [ITEMS_CENTER]   = {0x10c0b971, 0x40,  0xa6e8013ea93cc271},
        [ITEMS_START]    = {0x10c0b8e9, 0x40,  0x4614a31b2f9fb7be},
        [FLEX_1]         = {0x10c0bcda, 0x40,  0xe8cb6c3d8c077cae},
        [FLEX_NONE]      = {0x10c0c161, 0x40,  0x7656deba2e6412f9},
        [BUTTON_NEW]     = {0x1093678d, 0x40,  0xbde13e005a02bcc4},
        [BUTTON_CLICK]   = {0x10ad860f, 0x40,  0x91115e9e2aaa6776},
        [BUTTON_RENDER]  = {0x14f2ff60, 0x40,  0x4beda793358eba92},
        [NODE_ID]        = {0x1094541f, 0x40,  0xc1a3084e85686bce},
        [MIN_W]          = {0x10a5cc58, 0x40,  0x829bdc0430f45e93},
        [OVERFLOW_HIDDEN]= {0x10c0bbfc, 0x40,  0x4412834feccdf08b},
        [JUSTIFY_CENTER] = {0x10c0bb74, 0x40,  0x14dae84067de4f1d},
        [SVG_NEW_STR]    = {0x14b37900, 0x40,  0xe7bcb03af681c331},
        [FLEX_ROW]       = {0x10c0c8fa, 0x40,  0x8113ed7e569a23b0},
        [SVG_CHILD]      = {0x149b1af0, 0x40,  0x0ee2f1128b4b96ee},
        [APP_NOTIFY]     = {0x166a2580, 0x40,  0xcdcc3d5dd8ee6ac9},
        [INPUT_NEW]      = {0x119173f3, 0x40,  0xbb9215152cba9b07},
        [INPUT_RENDER]   = {0x119f4b23, 0x40,  0x2c88ef533c13c765},
        [INPUT_NODE]     = {0x119738b9, 0x40,  0x44c2437735977612},
        [REACTION_SLOT]  = {0xd209d09,  0x40,  0xec353060caf9ccc3},  // (these: their start only)
        [PILL_CONTENTS]  = {0x1121bc21, 0x40,  0x591da2c2a6120f72},
        [NODE_IMAGE]     = {0x14b37ca0, 0x40,  0x501e2320b1aa46a6},
        [NODE_PUSH]      = {0x13ead798, 0x40,  0x80eaae9e46cd301a},
        [NODE_MARGIN_LEFT]={0x10a5c26f, 0x40,  0xd7093a403071c997},
        [CURRENT_VIEW]   = {0x166d4ae0, 0x1c,  0x4047ff86d3beee3a},  // as quick_reply's QR_VIEW
        // QuickCSS: Phoenix's "app-wide redraw" (that text) calls REFRESH, its callers SYNC_THEMES just before
        [SYNC_THEMES]    = {0x155f90c0, 0x40, 0xe1c70a1220033c11},
        [REFRESH]        = {0x16696a10, 0x40, 0xc8c25008cb79baec},
        [PAGE_SCROLL]    = {0xafd921e, 0x40, 0x4b644382b836aa61},   // the code with "us-panel-room" and "us-panel-bottom" whose caller has "us-page"
        [PAINT_QUAD]     = {0x166cc950, 0x40, 0xa8c6184e7b576e90},
    }, 0x1ab2c0e8, 0x1b567a68, 0x3e8, 0x38 - 0xcc0, 0x1aea0e38, 0x18 - 0xcc0, 0x1af01cb0,
       0x1adfcdc0, 752, 0x3c910ae453de414f,   // QuickCSS: the colour tokens' names (the same 752 as Windows)
       0x1b92d750},   // and the built-in themes: what the only `n * 0xc28` lookups index
    {"2.0.102170", {
        [TRANSLATE]      = {0x155fd8e0, 0x760, 0x6bf651087d18339c},
        [RUST_ALLOC]     = {0xfde4486,  0x5f,  0x23259bdd980962bb},
        [PAGE_SELECTED]  = {0x14002ae6, 0xf,   0x768b7bc6c5200803},
        [SIDEBAR_ROW]    = {0xaff9034,  0x40,  0xd78352c61182d037},  // its start only
        [SIDEBAR_LOGOUT] = {0xb0c9fee,  0xeb,  0x3c2b181948b80565},
        [VEC_GROW]       = {0xb0ab5c0,  0x30,  0x300301f8539c2095},
        [PHX_RENDER]     = {0x10bd5036, 0x40,  0x98808ba711d24532},  // its start only
        [SIDEBAR_RENDER] = {0xb0c6410,  0x40,  0xe9af42a1d4531c11},  // its start only
        [NODE_NEW]       = {0x14fee2a0, 0x40,  0xa73426692cefa81d},  // its start only
        [NODE_ADD]       = {0x10947005, 0x40,  0x8632e6e6711bc43f},  // (these: their start only)
        [NODE_FLEX]      = {0x10c0bfd6, 0x40,  0x5fe902bb5da3e1e4},
        [NODE_COL]       = {0x10c0c419, 0x40,  0x7ba3c3783b9d22a7},
        [NODE_GAP]       = {0x10a5c8dc, 0x40,  0x209b754ca7d4cbd8},
        [REM]            = {0x1627eabf, 0x2b,  0xddd3282bdb002c98},
        [TITLE_TEXT]     = {0x109f95db, 0x40,  0x459ee5c5e54eda2c},
        [DESC_TEXT]      = {0x109f956d, 0x40,  0xb459c968f903cbef},
        [SWITCH_ROW]     = {0x109fbccc, 0x40,  0x0e717ebb2df2340a},
        [SETTING_WRAP]   = {0x10b6e70a, 0x40,  0xc6c14921dd5117f8},
        [GROUP]          = {0x109f94ab, 0x40,  0x1c82aa8d822bffb2},
        [MSG_RC]         = {0x10aff60c, 0x40,  0x0e23e2f9c1347ef1},
        [PHX_MSG]        = {0x10a705b8, 0x40,  0xd7d7f35988b9c881},
        [PHX_MSG2]       = {0x10ab8335, 0x40,  0xab8b8140f701a4a7},
        [SVG_RENDER]     = {0x165ef850, 0x40,  0x828cf6288fe244e4},
        [STR_OF]         = {0x16764220, 0x40,  0x0d18841d0bb31dab},
        [DIV_NEW]        = {0x1671b6e0, 0x170, 0x3dea232d79028300},
        [DIV_INTO_ANY]   = {0x164f8fb0, 0x1d0, 0xc69ff9e60338ae2d},
        [NAME_RENDER]    = {0x1498d12c, 0x40,  0x446d04cb65ad96f5},  // its start only
        [ICON_RENDER]    = {0x1551b270, 0x40,  0x0949a12c4b51cebf},  // its start only
        [THEME]          = {0x155a4940, 0x40,  0xcb6af36edca8fdf5},  // its start only
        [NAME_VIEW]      = {0x14992782, 0x40,  0x59411e6da22fe647},  // its start only
        [CHILDREN_PUSH]  = {0x165bbf60, 0x200, 0x2e1b480cde739be3},
        [DIV_FLEX]       = {0x16760460, 0x80,  0x6898e3e32c1f03b6},
        [DIV_FLEX_COL]   = {0x16760780, 0x80,  0xc2b294e40f5b5596},
        [LOGIN_FORM]     = {0x119e458a, 0x40,  0x28467873eaa66714},  // (these: their start only)
        [LOGIN_MSG]      = {0x119a5698, 0x40,  0x436e58792950e49f},
        [NODE_FULL]      = {0x11a604ee, 0x5a,  0x4bae694380e7fc1c},
        [QR_COLUMN]      = {0x119e6b7d, 0x40,  0x7bb7c4a4b6cbd2b2},  // its start only
        [TEXT_STYLE]     = {0x10c0c63f, 0x40,  0xf4131dfe75f1d21b},  // (these: their start only)
        [TEXT_COLOR]     = {0x10c0c5af, 0x40,  0x18e167dc0e04b4ee},
        [TEXT_SET]       = {0x109473ca, 0x40,  0x3f97a8198c2b950d},
        [DIVIDER]        = {0x109f8a2f, 0x40,  0xbd0b3ff59f19908f},
        [BG]             = {0x10c0c8a2, 0x40,  0x13697fa34de225e8},
        [BORDER_1]       = {0x10c0c3c7, 0x40,  0x5a3052f281e79a3c},
        [BORDER_COLOR]   = {0x10c0c5f7, 0x40,  0x04771644fd8a737a},
        [ROUNDED]        = {0x10a5cc74, 0x40,  0x469102c8ce8d703f},
        [PAD]            = {0x10a5c425, 0x40,  0x52bd53274ce3a333},
        [SIZE]           = {0x10a5c9eb, 0x40,  0xa24a3030a2e3af5a},
        [FLEX_WRAP]      = {0x10c0c516, 0x40,  0xf138e30eb4b7bfd3},
        [ITEMS_CENTER]   = {0x10c0bcb1, 0x40,  0xd93954d362a8988b},
        [ITEMS_START]    = {0x10c0bc29, 0x40,  0xa7020bfe945c840a},
        [FLEX_1]         = {0x10c0c01a, 0x40,  0xff8cdd1c03c80672},
        [FLEX_NONE]      = {0x10c0c4a1, 0x40,  0xaf2143355d7a2027},
        [BUTTON_NEW]     = {0x10936acd, 0x40,  0x8644a59eba02b299},
        [BUTTON_CLICK]   = {0x10ad894f, 0x40,  0xc0d617b42e477df0},
        [BUTTON_RENDER]  = {0x14f302a0, 0x40,  0x4beda793358eba92},
        [NODE_ID]        = {0x1094575f, 0x40,  0xfb88e7d85ed0e14c},
        [MIN_W]          = {0x10a5cf98, 0x40,  0xf1f723649a9d91bd},
        [OVERFLOW_HIDDEN]= {0x10c0bf3c, 0x40,  0x8b4bac884864ef68},
        [JUSTIFY_CENTER] = {0x10c0beb4, 0x40,  0x9cdadc5495ddba13},
        [SVG_NEW_STR]    = {0x14b37c40, 0x40,  0xde5cbb3d71a41893},
        [FLEX_ROW]       = {0x10c0cc3a, 0x40,  0x069360c7cd5363e8},
        [SVG_CHILD]      = {0x149b1e30, 0x40,  0x5ab4243eedd7db98},
        [APP_NOTIFY]     = {0x166a28c0, 0x40,  0x4baa27acc4c3e513},
        [INPUT_NEW]      = {0x11917733, 0x40,  0x4d4a5c6fceffb420},
        [INPUT_RENDER]   = {0x119f4e63, 0x40,  0x9970f4e96ab3c5c3},
        [INPUT_NODE]     = {0x11973bf9, 0x40,  0x2e11c0f75d0469d4},
        [REACTION_SLOT]  = {0xd20a049,  0x40,  0xec353060caf9ccc3},  // (these: their start only)
        [PILL_CONTENTS]  = {0x1121bf61, 0x40,  0x7650d0d9ded540a8},
        [NODE_IMAGE]     = {0x14b37fe0, 0x40,  0x501e2320b1aa46a6},
        [NODE_PUSH]      = {0x13eadad8, 0x40,  0x27f995ecc5e6bd78},
        [NODE_MARGIN_LEFT]={0x10a5c5af, 0x40,  0xef27a491ef31a1e9},
        [CURRENT_VIEW]   = {0x166d4e20, 0x1c,  0x4047ff86d3beee3a},  // as quick_reply's QR_VIEW
        // QuickCSS: Phoenix's "app-wide redraw" (that text) calls REFRESH, its callers SYNC_THEMES just before
        [SYNC_THEMES]    = {0x155f9400, 0x40, 0x6348e89dc6d39569},
        [REFRESH]        = {0x16696d50, 0x40, 0xd462a3b9120a6926},
        [PAGE_SCROLL]    = {0xafd955e, 0x40, 0x52d68341579e6ba7},   // the code with "us-panel-room" and "us-panel-bottom" whose caller has "us-page"
        [PAINT_QUAD]     = {0x166ccc90, 0x40, 0xa8c6184e7b576e90},
    }, 0x1ab2c5e8, 0x1b567f68, 0x3e8, 0x38 - 0xcc0, 0x1aea1338, 0x18 - 0xcc0, 0x1af021b0,
       0x1adfd2c0, 752, 0x3c910ae453de414f,   // QuickCSS: the colour tokens' names (the same 752 as Windows)
       0x1b92dc50},
    {"2.0.102204", {
        [TRANSLATE]      = {0x15606f30, 0x760, 0x5537558ac246adef},
        [RUST_ALLOC]     = {0xfdea7c6,  0x5f,  0x285d708f5642998e},
        [PAGE_SELECTED]  = {0x1400c166, 0xf,   0x768b7bc6c5200803},
        [SIDEBAR_ROW]    = {0xaffaff4,  0x40,  0xc2b8245a66b483b9},  // its start only
        [SIDEBAR_LOGOUT] = {0xb0cbfae,  0xeb,  0x01c87a1c7a6cc34e},
        [VEC_GROW]       = {0xb0ad580,  0x30,  0xdb9a942155e23625},
        [PHX_RENDER]     = {0x10bdb376, 0x40,  0x98808ba711d24532},  // its start only
        [SIDEBAR_RENDER] = {0xb0c83d0,  0x40,  0xe9afd2a1d45410c1},  // its start only
        [NODE_NEW]       = {0x14ff78f0, 0x40,  0xa73426692cefa81d},  // its start only
        [NODE_ADD]       = {0x1094d345, 0x40,  0xd2abb22ae3b1ab0c},  // (these: their start only)
        [NODE_FLEX]      = {0x10c12316, 0x40,  0x47caac337ee580fd},
        [NODE_COL]       = {0x10c12759, 0x40,  0xe48570fa34e9326f},
        [NODE_GAP]       = {0x10a62c1c, 0x40,  0x1a537bb720912d4e},
        [REM]            = {0x1628810f, 0x2b,  0xddd3282bdb002c98},
        [TITLE_TEXT]     = {0x109ff91b, 0x40,  0x37fa26798a8c2bc7},
        [DESC_TEXT]      = {0x109ff8ad, 0x40,  0xada17e4bad126d9a},
        [SWITCH_ROW]     = {0x10a0200c, 0x40,  0x0e717ebb2df2340a},
        [SETTING_WRAP]   = {0x10b74a4a, 0x40,  0xba025cdd1d835215},
        [GROUP]          = {0x109ff7eb, 0x40,  0xfb8b9f87fc1801a6},
        [MSG_RC]         = {0x10b0594c, 0x40,  0xad18eda146851125},
        [PHX_MSG]        = {0x10a768f8, 0x40,  0x74763a742f50d46d},
        [PHX_MSG2]       = {0x10abe675, 0x40,  0x8f160eee08aa6f37},
        [SVG_RENDER]     = {0x165f8e90, 0x40,  0x828cf6288fe244e4},
        [STR_OF]         = {0x1676d860, 0x40,  0x0d18841d0bb31dab},
        [DIV_NEW]        = {0x16724d20, 0x170, 0x3d8ef6a02557788d},
        [DIV_INTO_ANY]   = {0x165025f0, 0x1d0, 0x7d38f5e580f91fde},
        [NAME_RENDER]    = {0x1499677c, 0x40,  0x446d04cb65ad96f5},  // its start only
        [ICON_RENDER]    = {0x155248c0, 0x40,  0x552efd0bb8cf2697},  // its start only
        [THEME]          = {0x155adf90, 0x40,  0x464b9174d9959dfc},  // its start only
        [NAME_VIEW]      = {0x1499bdd2, 0x40,  0x59411e6da22fe647},  // its start only
        [CHILDREN_PUSH]  = {0x165c55a0, 0x200, 0x7ba2a464db2a1238},
        [DIV_FLEX]       = {0x16769aa0, 0x80,  0x178c09c6feaafeb2},
        [DIV_FLEX_COL]   = {0x16769dc0, 0x80,  0x961db9ac29881912},
        [LOGIN_FORM]     = {0x119ea8ca, 0x40,  0x028bd4b33a5c25fb},  // (these: their start only)
        [LOGIN_MSG]      = {0x119ab9d8, 0x40,  0x5f61fb372cb5d072},
        [NODE_FULL]      = {0x11a6682e, 0x5a,  0xd11850a33cef7430},
        [QR_COLUMN]      = {0x119ecebd, 0x40,  0x1a235d568dc2bab4},  // its start only
        [TEXT_STYLE]     = {0x10c1297f, 0x40,  0xab3903a4502e3beb},  // (these: their start only)
        [TEXT_COLOR]     = {0x10c128ef, 0x40,  0x5f7012e54352388e},
        [TEXT_SET]       = {0x1094d70a, 0x40,  0x3f97a8198c2b950d},
        [DIVIDER]        = {0x109fed6f, 0x40,  0x2164b9551d8ea599},
        [BG]             = {0x10c12be2, 0x40,  0x3970f9d225fe3967},
        [BORDER_1]       = {0x10c12707, 0x40,  0x635d2b4a41dac0a9},
        [BORDER_COLOR]   = {0x10c12937, 0x40,  0xfd12974ab827ff10},
        [ROUNDED]        = {0x10a62fb4, 0x40,  0xb63b11a9bcda1cda},
        [PAD]            = {0x10a62765, 0x40,  0xbef0a7bd0ca70c26},
        [SIZE]           = {0x10a62d2b, 0x40,  0x2807b4afee6f066e},
        [FLEX_WRAP]      = {0x10c12856, 0x40,  0x952de6737112b925},
        [ITEMS_CENTER]   = {0x10c11ff1, 0x40,  0xb9d8bc84f2bbb01d},
        [ITEMS_START]    = {0x10c11f69, 0x40,  0xdce628db7548bd36},
        [FLEX_1]         = {0x10c1235a, 0x40,  0x4691e72cc3163aee},
        [FLEX_NONE]      = {0x10c127e1, 0x40,  0xfdd92c169204a540},
        [BUTTON_NEW]     = {0x1093ce0d, 0x40,  0x20d33baf83b38c38},
        [BUTTON_CLICK]   = {0x10adec8f, 0x40,  0xd28c800bff985921},
        [BUTTON_RENDER]  = {0x14f398f0, 0x40,  0x4beda793358eba92},
        [NODE_ID]        = {0x1094ba9f, 0x40,  0xf89bf91556cfc58f},
        [MIN_W]          = {0x10a632d8, 0x40,  0xfd43330224322cfc},
        [OVERFLOW_HIDDEN]= {0x10c1227c, 0x40,  0x2810f46a8a70857c},
        [JUSTIFY_CENTER] = {0x10c121f4, 0x40,  0x7c1ad146d674863d},
        [SVG_NEW_STR]    = {0x14b41290, 0x40,  0xa7fa4f33626b178b},
        [FLEX_ROW]       = {0x10c12f7a, 0x40,  0x1befe8542409d034},
        [SVG_CHILD]      = {0x149bb480, 0x40,  0xc256efacf0db3420},
        [APP_NOTIFY]     = {0x166abf00, 0x40,  0x26239ce9b9833bed},
        [INPUT_NEW]      = {0x1191da73, 0x40,  0x02ca0a988b49ca83},
        [INPUT_RENDER]   = {0x119fb1a3, 0x40,  0x86d7e7cb2e218cae},
        [INPUT_NODE]     = {0x11979f39, 0x40,  0x58aa8879c44d3009},
        [REACTION_SLOT]  = {0xd20c009,  0x40,  0xec353060caf9ccc3},  // (these: their start only)
        [PILL_CONTENTS]  = {0x112222a1, 0x40,  0x502fc79dcadbdbe1},
        [NODE_IMAGE]     = {0x14b41630, 0x40,  0x501e2320b1aa46a6},
        [NODE_PUSH]      = {0x13eb7158, 0x40,  0x17fb06fb8f351e50},
        [NODE_MARGIN_LEFT]={0x10a628ef, 0x40,  0x4411240fca9c09a8},
        [CURRENT_VIEW]   = {0x166de460, 0x1c,  0x4047ff86d3beee3a},  // as quick_reply's QR_VIEW
        // QuickCSS: Phoenix's "app-wide redraw" (that text) calls REFRESH, its callers SYNC_THEMES just before
        [SYNC_THEMES]    = {0x15602a50, 0x40, 0xf8d2348877333aea},
        [REFRESH]        = {0x166a0390, 0x40, 0xf6a8ac4f62850150},
        [PAGE_SCROLL]    = {0xafdb51e, 0x40, 0x98df936e71518c1a},   // the code with "us-panel-room" and "us-panel-bottom" whose caller has "us-page"
        [PAINT_QUAD]     = {0x166d62d0, 0x40, 0xa8c6184e7b576e90},
    }, 0x1ab35128, 0x1b570db8, 0x3e8, 0x38 - 0xcc0, 0x1aeaa178, 0x18 - 0xcc0, 0x1af0aff0,
       0x1ae05e00, 752, 0x3c910ae453de414f,   // QuickCSS: the colour tokens' names (the same 752 as Windows)
       0x1b936c50},
};
// WhoReacted (2.0.101989): the first bytes of the two hooked functions (pushes and moves only, no rip).
#define HAVE_REACTION_SLOT_START
static const uint8_t REACTION_SLOT_START[16] = { // push rbp, r15, r14, rbx; sub rsp, 0x688; mov r15, rcx
    0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x81, 0xec, 0x88, 0x06, 0x00, 0x00, 0x49, 0x89, 0xcf,
};
static const uint8_t PILL_CONTENTS_START[15] = { // push rbp, r15, r14, r12, rbx; sub rsp, 0x170
    0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x70, 0x01, 0x00, 0x00,
};
static const uint8_t PAGE_SCROLL_START[14] = {  // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x28
    0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x28,
};
// Gradients: PAINT_QUAD's first bytes, and where a Window has its size (what it clips to when there is no other mask)
#define HAVE_PAINT_QUAD_START
#define WINDOW_SIZE 0x3c40
static const uint8_t PAINT_QUAD_START[17] = {  // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x2d8
    0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x02, 0x00, 0x00,
};
// THEME's first bytes, up to its first call: through a GOT slot (ff 15), made again by hook_call
#define HAVE_THEME_START
static const uint8_t THEME_START[12] = {        // push r15, r14, rbx; sub rsp, 0x60; mov rbx, rdi (then call [rip+..])
    0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x60, 0x48, 0x89, 0xfb,
};

// The page-name list's "Phoenix", from its lea to the end of the key's hash (ui/page_title.c)
static const struct { const char *version; struct fn site; } PAGE_NAMES[] = {
    {"2.0.101989", {0x14002863, 0x36, 0xeaacb5a037d2850d}},
    {"2.0.102170", {0x14002ba3, 0x36, 0xb01504cc86dd9ae4}},
    {"2.0.102204", {0x1400c223, 0x36, 0x6a32e5cd4a01446c}},
    {"2.0.102217", {0x14a465ef, 0x36, 0x39023c09431094a7}},   // Canary
};
