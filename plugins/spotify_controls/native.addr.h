// SPDX-License-Identifier: GPL-3.0-or-later
// SpotifyControls: panel.h's table, as in call_timer/native.addr.h, which says how each was found

enum {
    SC_NODE_STYLE = PANEL_WAIT + 1,   // node -> &mut StyleRefinement, as in oneko.addr.h
    SC_TEXT_NEW,                      // for boxes.h, as in in_app_notices/native.addr.h
    SC_TEXT_INTO_ANY,
    SC_STYLE_DEBUG,
    SC_NODE_DATA,                     // &node -> its data, what SC_NODE_STYLE calls first
    SC_NODE_RARE,                     // that data -> &mut its rare fields, made if it has none
    SC_IS_OVER,                       // (a hitbox's id, window) -> is the pointer on it
    SC_NFN
};
enum { SC_NDATA };

static const struct native_build SC_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [PANEL_RENDER]        = {0x11e843e9, 0x40, 0x25af23133e573b42},
        [PANEL_ACCOUNT]       = {0x11f00564, 0x40, 0x5b1f0ceebd01cb37},
        [PANEL_DISPATCH]      = {0x11bb863f, 0x40, 0x1a7b944b6dc41cf0},
        [PANEL_NOTIFY]        = {0x166a2580, 0x40, 0xcdcc3d5dd8ee6ac9},
        [PANEL_NODE_NEW]      = {0x14fedf60, 0x40, 0xa73426692cefa81d},
        [PANEL_NODE_ADD]      = {0x10946cc5, 0x40, 0x6580787bf9793818},
        [PANEL_NODE_FLEX]     = {0x10c0bc96, 0x40, 0xd2d2ba5b87412466},
        [PANEL_NODE_COL]      = {0x10c0c0d9, 0x40, 0x1e0b2c14c2533d9c},
        [PANEL_NODE_GAP]      = {0x10a5c59c, 0x40, 0x9a5cf9e41bcb1ba2},
        [PANEL_MARGIN_LEFT]   = {0x10a5c26f, 0x40, 0xd7093a403071c997},
        [PANEL_TEXT_SET]      = {0x1094708a, 0x40, 0x3f97a8198c2b950d},
        [PANEL_TEXT_HSLA]     = {0x13f9a722, 0x40, 0x9b075d1c2d9b4743},
        [PANEL_BUTTON_NEW]    = {0x1093678d, 0x40, 0xbde13e005a02bcc4},
        [PANEL_BUTTON_CLICK]  = {0x10ad860f, 0x40, 0x91115e9e2aaa6776},
        [PANEL_BUTTON_RENDER] = {0x14f2ff60, 0x40, 0x4beda793358eba92},
        [PANEL_WAIT]          = {0x189ef94a, 0x40, 0x7f5fe6232d446847},
        [SC_NODE_STYLE]       = {0xb1079c2, 0x7a, 0x0cbba21df3cd5971},
        [SC_TEXT_NEW]         = {0x152490c0, 0x180, 0x55590f5f35e99e17},
        [SC_TEXT_INTO_ANY]    = {0x1571af90, 0x40, 0x087550e31632ce8c},
        [SC_STYLE_DEBUG]      = {0x167487b0, 0xab0, 0xa264eeeee4e02ccc},
        [SC_NODE_DATA]        = {0x15068460, 0x40, 0x33afc03823e16081},
        [SC_NODE_RARE]        = {0x14dab5d0, 0x40, 0xde1602eca8817402},
        [SC_IS_OVER]          = {0x166b1a90, 0x40, 0xd34c5ec2bf8393e8},
     },
     .start = {
        [PANEL_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x1000
        [PANEL_ACCOUNT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x68, 0x03, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x368
        [PANEL_DISPATCH] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x10, 0x49, 0x89, 0xcf),   // push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x10; mov r15, rcx
        [PANEL_WAIT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp; push r15; push r14; push rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
     }},
    {"2.0.102170",
     .fn = {
        [PANEL_RENDER]        = {0x11e84729, 0x40, 0x25af23133e573b42},
        [PANEL_ACCOUNT]       = {0x11f008a4, 0x40, 0x5b1f0ceebd01cb37},
        [PANEL_DISPATCH]      = {0x11bb897f, 0x40, 0x889c90a885dfc21e},
        [PANEL_NOTIFY]        = {0x166a28c0, 0x40, 0x4baa27acc4c3e513},
        [PANEL_NODE_NEW]      = {0x14fee2a0, 0x40, 0xa73426692cefa81d},
        [PANEL_NODE_ADD]      = {0x10947005, 0x40, 0x8632e6e6711bc43f},
        [PANEL_NODE_FLEX]     = {0x10c0bfd6, 0x40, 0x5fe902bb5da3e1e4},
        [PANEL_NODE_COL]      = {0x10c0c419, 0x40, 0x7ba3c3783b9d22a7},
        [PANEL_NODE_GAP]      = {0x10a5c8dc, 0x40, 0x209b754ca7d4cbd8},
        [PANEL_MARGIN_LEFT]   = {0x10a5c5af, 0x40, 0xef27a491ef31a1e9},
        [PANEL_TEXT_SET]      = {0x109473ca, 0x40, 0x3f97a8198c2b950d},
        [PANEL_TEXT_HSLA]     = {0x13f9aa62, 0x40, 0xede408d6b73a25b8},
        [PANEL_BUTTON_NEW]    = {0x10936acd, 0x40, 0x8644a59eba02b299},
        [PANEL_BUTTON_CLICK]  = {0x10ad894f, 0x40, 0xc0d617b42e477df0},
        [PANEL_BUTTON_RENDER] = {0x14f302a0, 0x40, 0x4beda793358eba92},
        [PANEL_WAIT]          = {0x189efe6a, 0x40, 0x8606e28c191b5e47},
        [SC_NODE_STYLE]       = {0xb107d02, 0x7a, 0xfbdeebf5bc4e650e},
        [SC_TEXT_NEW]         = {0x15249400, 0x180, 0xcb8e6179f3f22366},
        [SC_TEXT_INTO_ANY]    = {0x1571b2d0, 0x40, 0x1d5fb18c6034bbfe},
        [SC_STYLE_DEBUG]      = {0x16748af0, 0xab0, 0xd058a45804870bfa},
        [SC_NODE_DATA]        = {0x150687a0, 0x40, 0x33afc03823e16081},
        [SC_NODE_RARE]        = {0x14dab910, 0x40, 0x4e2a82aae7484be3},
        [SC_IS_OVER]          = {0x166b1dd0, 0x40, 0xd34c5ec2bf8393e8},
     },
     .start = {
        [PANEL_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x1000
        [PANEL_ACCOUNT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x68, 0x03, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x368
        [PANEL_DISPATCH] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x10, 0x49, 0x89, 0xcf),   // push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x10; mov r15, rcx
        [PANEL_WAIT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp; push r15; push r14; push rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
     }},
    {"2.0.102204",
     .fn = {
        [PANEL_RENDER]        = {0x11e8aa69, 0x40, 0x25af23133e573b42},
        [PANEL_ACCOUNT]       = {0x11f06be4, 0x40, 0x5b1f0ceebd01cb37},
        [PANEL_DISPATCH]      = {0x11bbecbf, 0x40, 0xc9b085553c4abca4},
        [PANEL_NOTIFY]        = {0x166abf00, 0x40, 0x26239ce9b9833bed},
        [PANEL_NODE_NEW]      = {0x14ff78f0, 0x40, 0xa73426692cefa81d},
        [PANEL_NODE_ADD]      = {0x1094d345, 0x40, 0xd2abb22ae3b1ab0c},
        [PANEL_NODE_FLEX]     = {0x10c12316, 0x40, 0x47caac337ee580fd},
        [PANEL_NODE_COL]      = {0x10c12759, 0x40, 0xe48570fa34e9326f},
        [PANEL_NODE_GAP]      = {0x10a62c1c, 0x40, 0x1a537bb720912d4e},
        [PANEL_MARGIN_LEFT]   = {0x10a628ef, 0x40, 0x4411240fca9c09a8},
        [PANEL_TEXT_SET]      = {0x1094d70a, 0x40, 0x3f97a8198c2b950d},
        [PANEL_TEXT_HSLA]     = {0x13fa40e2, 0x40, 0x0776c8a466aa7b02},
        [PANEL_BUTTON_NEW]    = {0x1093ce0d, 0x40, 0x20d33baf83b38c38},
        [PANEL_BUTTON_CLICK]  = {0x10adec8f, 0x40, 0xd28c800bff985921},
        [PANEL_BUTTON_RENDER] = {0x14f398f0, 0x40, 0x4beda793358eba92},
        [PANEL_WAIT]          = {0x189f94aa, 0x40, 0xad12dfb8e3576917},
        [SC_NODE_STYLE]       = {0xb109cc2, 0x7a, 0x57b2ca4ab89491df},
        [SC_TEXT_NEW]         = {0x15252a50, 0x180, 0x959ed3a7258fce61},
        [SC_TEXT_INTO_ANY]    = {0x15724920, 0x40, 0xbda7488934f47106},
        [SC_STYLE_DEBUG]      = {0x16752130, 0xab0, 0xa5b7d1799c82c9d4},
        [SC_NODE_DATA]        = {0x15071df0, 0x40, 0x33afc03823e16081},
        [SC_NODE_RARE]        = {0x14db4f60, 0x40, 0x6994e8f0d1f35922},
        [SC_IS_OVER]          = {0x166bb410, 0x40, 0xd34c5ec2bf8393e8},
     },
     .start = {
        [PANEL_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x1000
        [PANEL_ACCOUNT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x68, 0x03, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x368
        [PANEL_DISPATCH] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x10, 0x49, 0x89, 0xcf),   // push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x10; mov r15, rcx
        [PANEL_WAIT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp; push r15; push r14; push rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [PANEL_RENDER]        = {0x8d9b544, 0x40, 0xafc966233c680108},
        [PANEL_ACCOUNT]       = {0x12b5a2ee, 0x40, 0x124477fff4c72422},
        [PANEL_DISPATCH]      = {0x88ca84e, 0x40, 0x2396398696cb8dbd},
        [PANEL_NOTIFY]        = {0xb929330, 0x40, 0x8e002300204e6eb8},
        [PANEL_NODE_NEW]      = {0xaf97d60, 0x40, 0x3bc2fe7ee96c7dc8},
        [PANEL_NODE_ADD]      = {0x7726ae9, 0x40, 0x5e4bbf6f98442a78},
        [PANEL_NODE_FLEX]     = {0x795aa5b, 0x33, 0x796260f7b6e4e831},
        [PANEL_NODE_COL]      = {0x795af75, 0x33, 0x95d62456f13197f7},
        [PANEL_NODE_GAP]      = {0xd78e4, 0x4e, 0x7505feba06890135},
        [PANEL_MARGIN_LEFT]   = {0xa0609e3, 0x40, 0x7f6edb496516b594},
        [PANEL_TEXT_SET]      = {0x772706e, 0x40, 0x7ef169944164316e},
        [PANEL_TEXT_HSLA]     = {0xa0600fb, 0x40, 0xb9f81fb719d00734},
        [PANEL_BUTTON_NEW]    = {0x39f3e, 0x40, 0x531ce078266a2dcc},
        [PANEL_BUTTON_CLICK]  = {0x785cab5, 0x40, 0xde14383258e2182f},
        [PANEL_BUTTON_RENDER] = {0xaed2b60, 0x40, 0x966eeb61e2212060},
        [PANEL_WAIT]          = NOT_HERE,   // Linux only
        [SC_NODE_STYLE]       = {0x7947d3f, 0x7d, 0x3ae37d0a47d64b44},
        [SC_TEXT_NEW]         = {0xb0ee790, 0x159, 0xef9df3ffb8fcd472},
        [SC_TEXT_INTO_ANY]    = {0xb4b53a0, 0x40, 0x9aae3d5c6560257d},
        [SC_STYLE_DEBUG]      = {0xcfefa00, 0xb69, 0xe6d2a37fdbc22747},
        [SC_NODE_DATA]        = {0xafbaa30, 0x40, 0x6a435449877aef0d},
        [SC_NODE_RARE]        = {0xae2d9a0, 0x40, 0x7d005ac9156639bb},
        [SC_IS_OVER]          = {0xb92d100, 0x40, 0x87ed6db97624f657},
     },
     .start = {
        [PANEL_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0x58, 0x1f, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; mov eax, 0x1f58
        [PANEL_ACCOUNT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x04, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; sub rsp, 0x408
        [PANEL_DISPATCH] = START(0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x30, 0x4c, 0x89, 0xcb),   // push r15; push r14; push rsi; push rdi; push rbx; sub rsp, 0x30; mov rbx, r9
     }},
    {"2.0.102170",
     .fn = {
        [PANEL_RENDER]        = {0x8d9b544, 0x40, 0x2cfb623da9d818db},
        [PANEL_ACCOUNT]       = {0x12b5fb9e, 0x40, 0x124477fff4c72422},
        [PANEL_DISPATCH]      = {0x88ca84e, 0x40, 0x2396398696cb8dbd},
        [PANEL_NOTIFY]        = {0xb929330, 0x40, 0x8e002300204e6eb8},
        [PANEL_NODE_NEW]      = {0xaf97d60, 0x40, 0x3bc2fe7ee96c7dc8},
        [PANEL_NODE_ADD]      = {0x7726ae9, 0x40, 0x5e4bbf6f98442a78},
        [PANEL_NODE_FLEX]     = {0x795aa5b, 0x33, 0x796260f7b6e4e831},
        [PANEL_NODE_COL]      = {0x795af75, 0x33, 0x95d62456f13197f7},
        [PANEL_NODE_GAP]      = {0xd78e4, 0x4e, 0x7505feba06890135},
        [PANEL_MARGIN_LEFT]   = {0xa0609e3, 0x40, 0x7f6edb496516b594},
        [PANEL_TEXT_SET]      = {0x772706e, 0x40, 0x7ef169944164316e},
        [PANEL_TEXT_HSLA]     = {0xa0600fb, 0x40, 0xb9f81fb719d00734},
        [PANEL_BUTTON_NEW]    = {0x39f3e, 0x40, 0x195c2f79aa8a219d},
        [PANEL_BUTTON_CLICK]  = {0x785cab5, 0x40, 0x0a966190f5fe8857},
        [PANEL_BUTTON_RENDER] = {0xaed2b60, 0x40, 0x966eeb61e2212060},
        [PANEL_WAIT]          = NOT_HERE,   // Linux only
        [SC_NODE_STYLE]       = {0x7947d3f, 0x7d, 0xd9200f3f07180cbc},
        [SC_TEXT_NEW]         = {0xb0ee790, 0x159, 0x617700eb9decff53},
        [SC_TEXT_INTO_ANY]    = {0xb4b53a0, 0x40, 0xb79bd9113c04f9b5},
        [SC_STYLE_DEBUG]      = {0xcff1770, 0xb69, 0xd468e4f7265dcfe5},
        [SC_NODE_DATA]        = {0xafbaa30, 0x40, 0x6a435449877aef0d},
        [SC_NODE_RARE]        = {0xae2d9a0, 0x40, 0x7d005ac9156639bb},
        [SC_IS_OVER]          = {0xb92d100, 0x40, 0x87ed6db97624f657},
     },
     .start = {
        [PANEL_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0x58, 0x1f, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; mov eax, 0x1f58
        [PANEL_ACCOUNT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x04, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; sub rsp, 0x408
        [PANEL_DISPATCH] = START(0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x30, 0x4c, 0x89, 0xcb),   // push r15; push r14; push rsi; push rdi; push rbx; sub rsp, 0x30; mov rbx, r9
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [PANEL_RENDER]        = {0x10727cb68, 0x40, 0x6a9d5b0bc8b12bde},
        [PANEL_ACCOUNT]       = {0x1072b0ecc, 0x40, 0x082dac624b41627b},
        [PANEL_DISPATCH]      = {0x106edb154, 0x40, 0x7c1884d958510a77},
        [PANEL_NOTIFY]        = {0x10a9e8e0c, 0x40, 0x52321b65838ca427},
        [PANEL_NODE_NEW]      = {0x109cec8a0, 0x40, 0x111ed971e538fa15},
        [PANEL_NODE_ADD]      = {0x105d39c08, 0x40, 0xc912413243726f0f},
        [PANEL_NODE_FLEX]     = {0x105eab678, 0x40, 0xa7a11b7a0e321028},
        [PANEL_NODE_COL]      = {0x105eabb00, 0x40, 0x460d54a4c5392ddf},
        [PANEL_NODE_GAP]      = {0x105ddfc90, 0x40, 0x7a60789b40716d4b},
        [PANEL_MARGIN_LEFT]   = {0x105ddf924, 0x40, 0x809aa2cd21812299},
        [PANEL_TEXT_SET]      = {0x1054f3fe4, 0x40, 0x9f74ed5e191cafef},
        [PANEL_TEXT_HSLA]     = {0x1091cff18, 0x40, 0xff4fe06110012841},
        [PANEL_BUTTON_NEW]    = {0x105d2cd9c, 0x40, 0x1b2aa0a124985696},
        [PANEL_BUTTON_CLICK]  = {0x105e1e7a0, 0x40, 0x821c4b155b93a458},
        [PANEL_BUTTON_RENDER] = {0x109c994c0, 0x40, 0xe5da6c322012ba1a},
        [PANEL_WAIT]          = NOT_HERE,   // Linux only
        [SC_NODE_STYLE]       = {0x105e987a0, 0x9c, 0x8de5ce92f50e181c},
        [SC_TEXT_NEW]         = {0x109fafbf8, 0x134, 0x544e16941d994b9b},
        [SC_TEXT_INTO_ANY]    = {0x10a2536a4, 0x40, 0x3788fdf466798796},
        [SC_STYLE_DEBUG]      = {0x10aa3e2fc, 0xa20, 0x775777af65181cea},
        [SC_NODE_DATA]        = {0x109d01204, 0x40, 0x14510e49a4391367},
        [SC_NODE_RARE]        = {0x109c4594c, 0x40, 0xd6c5853129e155e2},
        [SC_IS_OVER]          = {0x10a9edc3c, 0x40, 0x209a5d65c397bf9a},
     },
     .start = {
        [PANEL_RENDER] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25, [sp, #0x10]; stp x24, x23, [sp, #0x20]; stp x22, x21, [sp, #0x30]
        [PANEL_ACCOUNT] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27, [sp, #0x10]; stp x26, x25, [sp, #0x20]; stp x24, x23, [sp, #0x30]
        [PANEL_DISPATCH] = START(A64(0xd10143ff), A64(0xa9015ff8), A64(0xa90257f6), A64(0xa9034ff4)),   // sub sp, sp, #0x50; stp x24, x23, [sp, #0x10]; stp x22, x21, [sp, #0x20]; stp x20, x19, [sp, #0x30]
     }},
    {"2.0.102170",
     .fn = {
        [PANEL_RENDER]        = {0x10727cb68, 0x40, 0x6a9d5b0bc8b12bde},
        [PANEL_ACCOUNT]       = {0x1072b0ecc, 0x40, 0x082dac624b41627b},
        [PANEL_DISPATCH]      = {0x106edb154, 0x40, 0x7c1884d958510a77},
        [PANEL_NOTIFY]        = {0x10a9e8e0c, 0x40, 0x52321b65838ca427},
        [PANEL_NODE_NEW]      = {0x109cec8a0, 0x40, 0x111ed971e538fa15},
        [PANEL_NODE_ADD]      = {0x105d39c08, 0x40, 0xc912413243726f0f},
        [PANEL_NODE_FLEX]     = {0x105eab678, 0x40, 0xa7a11b7a0e321028},
        [PANEL_NODE_COL]      = {0x105eabb00, 0x40, 0x460d54a4c5392ddf},
        [PANEL_NODE_GAP]      = {0x105ddfc90, 0x40, 0x7a60789b40716d4b},
        [PANEL_MARGIN_LEFT]   = {0x105ddf924, 0x40, 0x809aa2cd21812299},
        [PANEL_TEXT_SET]      = {0x1054f3fe4, 0x40, 0x9f74ed5e191cafef},
        [PANEL_TEXT_HSLA]     = {0x1091cff18, 0x40, 0xff4fe06110012841},
        [PANEL_BUTTON_NEW]    = {0x105d2cd9c, 0x40, 0x1b2aa0a124985696},
        [PANEL_BUTTON_CLICK]  = {0x105e1e7a0, 0x40, 0xc54e89616cd26171},
        [PANEL_BUTTON_RENDER] = {0x109c994c0, 0x40, 0xe5da6c322012ba1a},
        [PANEL_WAIT]          = NOT_HERE,   // Linux only
        [SC_NODE_STYLE]       = {0x105e987a0, 0x9c, 0xbd1174aff46e6498},
        [SC_TEXT_NEW]         = {0x109fafbf8, 0x134, 0xfe081d1243915a08},
        [SC_TEXT_INTO_ANY]    = {0x10a2536a4, 0x40, 0xb03a143ae556de33},
        [SC_STYLE_DEBUG]      = {0x10aa3e2fc, 0xa20, 0xf579aacef6e596c8},
        [SC_NODE_DATA]        = {0x109d01204, 0x40, 0x14510e49a4391367},
        [SC_NODE_RARE]        = {0x109c4594c, 0x40, 0xd6c5853129e155e2},
        [SC_IS_OVER]          = {0x10a9edc3c, 0x40, 0x209a5d65c397bf9a},
     },
     .start = {
        [PANEL_RENDER] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25, [sp, #0x10]; stp x24, x23, [sp, #0x20]; stp x22, x21, [sp, #0x30]
        [PANEL_ACCOUNT] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27, [sp, #0x10]; stp x26, x25, [sp, #0x20]; stp x24, x23, [sp, #0x30]
        [PANEL_DISPATCH] = START(A64(0xd10143ff), A64(0xa9015ff8), A64(0xa90257f6), A64(0xa9034ff4)),   // sub sp, sp, #0x50; stp x24, x23, [sp, #0x10]; stp x22, x21, [sp, #0x20]; stp x20, x19, [sp, #0x30]
     }},
#endif
    {0},
};
