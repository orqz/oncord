// SPDX-License-Identifier: GPL-3.0-or-later
// ReplyTimestamp: where Phoenix builds a reply's preview, and the node functions to add a text to
// it.

// RT_REPLY      reply(node, &preview, message id, &cx, flag, ...) -> node: the one function loading
//               the element id templates "\x0breply-name-\xc0", "\rreply-edited-\xc0" and
//               "\x12reply-styled-name-\xc0", formatted with the id of the row's message. Windows 4
//               + 5 words on the stack, Linux 6 + 4, macOS 8 + 1; no floats.
// RT_NODE_NEW, RT_NODE_ADD  oncord's own NODE_NEW and NODE_ADD
// RT_TEXT_SET   push_text(node, &SmolStr): its TEXT_SET; on macOS a 0xa8-byte copy that tags the 24
//               bytes 1 and pushes them with NODE_ADD's push
// RT_TEXT_HSLA  text colour(node, &Hsla): what the name producer (irc_colors/native.addr.h) sets
//               the name's colour with, the tag at +0x88 and the Hsla at +0x8c of the node's style

enum { RT_REPLY, RT_NODE_NEW, RT_NODE_ADD, RT_TEXT_SET, RT_TEXT_HSLA, RT_NFN };
enum { RT_NDATA };

static const struct native_build RT_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [RT_REPLY]     = {0x111a2189, 0x40, 0x2ad7665762901ff4},   // (these: their start only)
        [RT_NODE_NEW]  = {0x14fedf60, 0x40, 0xa73426692cefa81d},
        [RT_NODE_ADD]  = {0x10946cc5, 0x40, 0x6580787bf9793818},
        [RT_TEXT_SET]  = {0x1094708a, 0x40, 0x3f97a8198c2b950d},
        [RT_TEXT_HSLA] = {0x13f9a722, 0x40, 0x9b075d1c2d9b4743},
     },
     .start = {
        [RT_REPLY] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x1000
     }},
    {"2.0.102170",
     .fn = {
        [RT_REPLY]     = {0x111a24c9, 0x40, 0x2ad7665762901ff4},   // (these: their start only)
        [RT_NODE_NEW]  = {0x14fee2a0, 0x40, 0xa73426692cefa81d},
        [RT_NODE_ADD]  = {0x10947005, 0x40, 0x8632e6e6711bc43f},
        [RT_TEXT_SET]  = {0x109473ca, 0x40, 0x3f97a8198c2b950d},
        [RT_TEXT_HSLA] = {0x13f9aa62, 0x40, 0xede408d6b73a25b8},
     },
     .start = {
        [RT_REPLY] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x1000
     }},
    {"2.0.102204",
     .fn = {
        [RT_REPLY]     = {0x111a8809, 0x40, 0x2ad7665762901ff4},   // (these: their start only)
        [RT_NODE_NEW]  = {0x14ff78f0, 0x40, 0xa73426692cefa81d},
        [RT_NODE_ADD]  = {0x1094d345, 0x40, 0xd2abb22ae3b1ab0c},
        [RT_TEXT_SET]  = {0x1094d70a, 0x40, 0x3f97a8198c2b950d},
        [RT_TEXT_HSLA] = {0x13fa40e2, 0x40, 0x0776c8a466aa7b02},
     },
     .start = {
        [RT_REPLY] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x1000
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [RT_REPLY]     = {0x7dc7053, 0x40, 0x23b006dcb508a570},    // (these: their start only)
        [RT_NODE_NEW]  = {0xaf97d60, 0x40, 0x3bc2fe7ee96c7dc8},
        [RT_NODE_ADD]  = {0x7726ae9, 0x40, 0x5e4bbf6f98442a78},
        [RT_TEXT_SET]  = {0x772706e, 0x40, 0x7ef169944164316e},
        [RT_TEXT_HSLA] = {0xa0600fb, 0x40, 0xb9f81fb719d00734},
     },
     .start = {
        // the pushes and mov eax, 0x2478, up to its stack probe's call
        [RT_REPLY] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0x78, 0x24, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; mov eax, 0x2478
     }},
    {"2.0.102170",
     .fn = {
        [RT_REPLY]     = {0x7dc7053, 0x40, 0x9a718cc1eec0cb85},    // (these: their start only)
        [RT_NODE_NEW]  = {0xaf97d60, 0x40, 0x3bc2fe7ee96c7dc8},
        [RT_NODE_ADD]  = {0x7726ae9, 0x40, 0x5e4bbf6f98442a78},
        [RT_TEXT_SET]  = {0x772706e, 0x40, 0x7ef169944164316e},
        [RT_TEXT_HSLA] = {0xa0600fb, 0x40, 0xb9f81fb719d00734},
     },
     .start = {
        // the pushes and mov eax, 0x2478, up to its stack probe's call
        [RT_REPLY] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0x78, 0x24, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; mov eax, 0x2478
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [RT_REPLY]     = {0x106618b08, 0x40, 0xb17098596e8eb12f},  // (these: their start only)
        [RT_NODE_NEW]  = {0x109cec8a0, 0x40, 0x111ed971e538fa15},
        [RT_NODE_ADD]  = {0x105d39c08, 0x40, 0xc912413243726f0f},
        [RT_TEXT_SET]  = {0x1054f3fe4, 0x40, 0x9f74ed5e191cafef},
        [RT_TEXT_HSLA] = {0x1091cff18, 0x40, 0xff4fe06110012841},
     },
     .start = {
        [RT_REPLY] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
     }},
    {"2.0.102170",
     .fn = {
        [RT_REPLY]     = {0x106618b08, 0x40, 0xb17098596e8eb12f},  // (these: their start only)
        [RT_NODE_NEW]  = {0x109cec8a0, 0x40, 0x111ed971e538fa15},
        [RT_NODE_ADD]  = {0x105d39c08, 0x40, 0xc912413243726f0f},
        [RT_TEXT_SET]  = {0x1054f3fe4, 0x40, 0x9f74ed5e191cafef},
        [RT_TEXT_HSLA] = {0x1091cff18, 0x40, 0xff4fe06110012841},
     },
     .start = {
        [RT_REPLY] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
     }},
#endif
    {0},
};
