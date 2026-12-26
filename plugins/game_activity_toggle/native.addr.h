// SPDX-License-Identifier: GPL-3.0-or-later
// GameActivityToggle: panel.h's table, as in call_timer/native.addr.h, which says how each was found, and
// GAT_PAIR   pair(which: 0 microphone, 1 headphones, state, style, &menu) -> node: a button with its
//            arrow. The one function loading "user-panel-mute-options"; the account row calls it twice.
// GAT_TIP    tip(node, &text, 0, 0, 0) -> node with a tooltip: what GAT_PAIR passes the button's label to
//            right after giving it to the same node as its name. It puts a 0x60-byte Rc at the node's +0xa0.
// GAT_BOUNDS where the window gets the bounds of the view that is drawn next (window+0x2c08), in the function
//            QR_PLACE (quick_reply/native.addr.h) calls to draw a view again. Never called.

enum {
    GAT_PAIR = PANEL_WAIT + 1,
    GAT_TIP,
    GAT_BOUNDS,
    GAT_NFN
};
enum { GAT_NDATA };

static const struct native_build GAT_BUILDS[] = {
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
        [GAT_PAIR]            = {0x11f020fc, 0x40, 0x78a59b8941c72a4e},
        [GAT_TIP]             = {0x11ee3aae, 0x156, 0x1cebf277f73084ea},
        [GAT_BOUNDS]          = {0x16710966, 0x11, 0xcf78b0b8b3963f8a},   // movups [r12 + 0x2c08], xmm0; mov [r12 + 0x2c18], r10
     },
     .start = {
        [PANEL_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x1000
        [PANEL_ACCOUNT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x68, 0x03, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x368
        [PANEL_DISPATCH] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x10, 0x49, 0x89, 0xcf),   // push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x10; mov r15, rcx
        [PANEL_WAIT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp; push r15; push r14; push rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
        [GAT_PAIR] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x04, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x4a8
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
        [GAT_PAIR]            = {0x11f0243c, 0x40, 0x78a59b8941c72a4e},
        [GAT_TIP]             = {0x11ee3dee, 0x156, 0x1d32173b84d15a8d},
        [GAT_BOUNDS]          = {0x16710ca6, 0x11, 0xcf78b0b8b3963f8a},   // movups [r12 + 0x2c08], xmm0; mov [r12 + 0x2c18], r10
     },
     .start = {
        [PANEL_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x1000
        [PANEL_ACCOUNT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x68, 0x03, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x368
        [PANEL_DISPATCH] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x10, 0x49, 0x89, 0xcf),   // push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x10; mov r15, rcx
        [PANEL_WAIT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp; push r15; push r14; push rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
        [GAT_PAIR] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x04, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x4a8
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
        [GAT_PAIR]            = {0x11f0877c, 0x40, 0x78a59b8941c72a4e},
        [GAT_TIP]             = {0x11eea12e, 0x156, 0xca764810eb8582d2},
        [GAT_BOUNDS]          = {0x1671a2e6, 0x11, 0xcf78b0b8b3963f8a},   // movups [r12 + 0x2c08], xmm0; mov [r12 + 0x2c18], r10
     },
     .start = {
        [PANEL_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x1000
        [PANEL_ACCOUNT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x68, 0x03, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x368
        [PANEL_DISPATCH] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x10, 0x49, 0x89, 0xcf),   // push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x10; mov r15, rcx
        [PANEL_WAIT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp; push r15; push r14; push rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
        [GAT_PAIR] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x04, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x4a8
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
        [GAT_PAIR]            = {0x12b5d966, 0x40, 0x75d2cd2a2a8a03ab},
        [GAT_TIP]             = {0x339c1b, 0x10d, 0x3a5b5ae789bb50af},
        [GAT_BOUNDS]          = {0xb9901b2, 0xf, 0x80f3ac0d22b99f94},   // movups [r13 + 0x2c08], xmm0; mov [r13 + 0x2c18], rsi
     },
     .start = {
        [PANEL_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0x58, 0x1f, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; mov eax, 0x1f58
        [PANEL_ACCOUNT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x04, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; sub rsp, 0x408
        [PANEL_DISPATCH] = START(0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x30, 0x4c, 0x89, 0xcb),   // push r15; push r14; push rsi; push rdi; push rbx; sub rsp, 0x30; mov rbx, r9
        [GAT_PAIR] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x18, 0x05, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; sub rsp, 0x518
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
        [GAT_PAIR]            = {0x12b63216, 0x40, 0x75d2cd2a2a8a03ab},
        [GAT_TIP]             = {0x339c1b, 0x10d, 0xa27b6937a1a2031c},
        [GAT_BOUNDS]          = {0xb9901b2, 0xf, 0x80f3ac0d22b99f94},   // movups [r13 + 0x2c08], xmm0; mov [r13 + 0x2c18], rsi
     },
     .start = {
        [PANEL_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0x58, 0x1f, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; mov eax, 0x1f58
        [PANEL_ACCOUNT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x04, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; sub rsp, 0x408
        [PANEL_DISPATCH] = START(0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x30, 0x4c, 0x89, 0xcb),   // push r15; push r14; push rsi; push rdi; push rbx; sub rsp, 0x30; mov rbx, r9
        [GAT_PAIR] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x18, 0x05, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; sub rsp, 0x518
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
        [GAT_PAIR]            = {0x1072b24d0, 0x40, 0x325c2121b3621064},
        [GAT_TIP]             = {0x1072bb4e0, 0x134, 0xd14ead24f21d104f},
        [GAT_BOUNDS]          = {0x10aa1d010, 0xc, 0x28715139d7364f73},   // mov w12, #0x2c08; str q0, [x20, x12]; str x15, [x20, #0x2c18]
     },
     .start = {
        [PANEL_RENDER] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25, [sp, #0x10]; stp x24, x23, [sp, #0x20]; stp x22, x21, [sp, #0x30]
        [PANEL_ACCOUNT] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27, [sp, #0x10]; stp x26, x25, [sp, #0x20]; stp x24, x23, [sp, #0x30]
        [PANEL_DISPATCH] = START(A64(0xd10143ff), A64(0xa9015ff8), A64(0xa90257f6), A64(0xa9034ff4)),   // sub sp, sp, #0x50; stp x24, x23, [sp, #0x10]; stp x22, x21, [sp, #0x20]; stp x20, x19, [sp, #0x30]
        [GAT_PAIR] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27, [sp, #0x10]; stp x26, x25, [sp, #0x20]; stp x24, x23, [sp, #0x30]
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
        [GAT_PAIR]            = {0x1072b24d0, 0x40, 0x325c2121b3621064},
        [GAT_TIP]             = {0x1072bb4e0, 0x134, 0xf08bc68a4f12b951},
        [GAT_BOUNDS]          = {0x10aa1d010, 0xc, 0x28715139d7364f73},   // mov w12, #0x2c08; str q0, [x20, x12]; str x15, [x20, #0x2c18]
     },
     .start = {
        [PANEL_RENDER] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25, [sp, #0x10]; stp x24, x23, [sp, #0x20]; stp x22, x21, [sp, #0x30]
        [PANEL_ACCOUNT] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27, [sp, #0x10]; stp x26, x25, [sp, #0x20]; stp x24, x23, [sp, #0x30]
        [PANEL_DISPATCH] = START(A64(0xd10143ff), A64(0xa9015ff8), A64(0xa90257f6), A64(0xa9034ff4)),   // sub sp, sp, #0x50; stp x24, x23, [sp, #0x10]; stp x22, x21, [sp, #0x20]; stp x20, x19, [sp, #0x30]
        [GAT_PAIR] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27, [sp, #0x10]; stp x26, x25, [sp, #0x20]; stp x24, x23, [sp, #0x30]
     }},
#endif
    {0},
};
