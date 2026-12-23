// SPDX-License-Identifier: GPL-3.0-or-later
// HideMedia: the author's name in a message header, and the functions that put a label after it.
// The same rows in every label plugin, so user_messages_pronouns/native.addr.h says how each was
// found. And
// HM_STICKERS  stickers(&props, &cx) -> node: a message's stickers ("stickers", a flex row), props +0x18
//              the list, +0x20 how many, +0x28 the message's id. It calls the one loop over 0x90-byte
//              stickers, whose body loads "STICKER_A11Y_LABEL". The message's body and a second place
//              call it.
enum { HM_NAME, HM_NODE_NEW, HM_NODE_ADD, HM_TEXT_SET, HM_TEXT_HSLA, HM_NODE_STYLE, HM_LINE, HM_LINE2, HM_STICKERS, HM_NFN };
enum { HM_NDATA };

static const struct native_build HM_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [HM_NAME]      = {0xe712526, 0x40, 0x2f30bd423b6ce8d7},   // (these: their start only)
        [HM_NODE_NEW]  = {0x14fedf60, 0x40, 0xa73426692cefa81d},
        [HM_NODE_ADD]  = {0x10946cc5, 0x40, 0x6580787bf9793818},
        [HM_TEXT_SET]  = {0x1094708a, 0x40, 0x3f97a8198c2b950d},
        [HM_TEXT_HSLA] = {0x13f9a722, 0x40, 0x9b075d1c2d9b4743},
        [HM_NODE_STYLE] = {0xb1079c2,  0x7a,  0x0cbba21df3cd5971},   // the whole function
        [HM_LINE] = {0xe713324, 0x40, 0xee9db2d12a774f4b},
        [HM_LINE2] = {0xe71317a, 0x40, 0xb91ee04ba07ba254},
        [HM_STICKERS] = {0x1134a9aa, 0x40, 0xd0a9845d0ade7b10},
     },
     .start = {
        [HM_NAME] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x98, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x298
        [HM_LINE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x78),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x78
        [HM_LINE2] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x68),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x68
        [HM_STICKERS] = START(0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x30, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push r15, r14, rbx; sub rsp, 0x30; mov rbx, rsi; mov r14, rdi
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [HM_NAME]      = {0x5f09d35, 0x40, 0x6319c2d977aa87fa},   // (these: their start only)
        [HM_NODE_NEW]  = {0xaf97d60, 0x40, 0x3bc2fe7ee96c7dc8},
        [HM_NODE_ADD]  = {0x7726ae9, 0x40, 0x5e4bbf6f98442a78},
        [HM_TEXT_SET]  = {0x772706e, 0x40, 0x7ef169944164316e},
        [HM_TEXT_HSLA] = {0xa0600fb, 0x40, 0xb9f81fb719d00734},
        [HM_NODE_STYLE] = {0x7947d3f,  0x7d,  0x3ae37d0a47d64b44},   // the whole function
        [HM_LINE] = {0x5f0b874, 0x40, 0x99595709c8a401a0},
        [HM_LINE2] = {0x5f0b5aa, 0x40, 0x99595709c8a401a0},
        [HM_STICKERS] = {0x817f547, 0x40, 0x10d70f553f7fd110},
     },
     .start = {
        [HM_NAME] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xe8, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x2e8
        [HM_LINE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, rsi, rdi, rbx; sub rsp, 0xb8
        [HM_LINE2] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, rsi, rdi, rbx; sub rsp, 0xb8
        [HM_STICKERS] = START(0x55, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x68, 0x48, 0x8d, 0x6c, 0x24, 0x60, 0x48, 0xc7, 0x45, 0x00, 0xfe, 0xff, 0xff, 0xff),   // push rbp, rsi, rdi, rbx; sub rsp, 0x68; lea rbp, [rsp + 0x60]; mov qword ptr [rbp], -2
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [HM_NAME]      = {0x103ae4b88, 0x40, 0x898e4f4e5fc2d201},   // (these: their start only)
        [HM_NODE_NEW]  = {0x109cec8a0, 0x40, 0x111ed971e538fa15},
        [HM_NODE_ADD]  = {0x105d39c08, 0x40, 0xc912413243726f0f},
        [HM_TEXT_SET]  = {0x1054f3fe4, 0x40, 0x9f74ed5e191cafef},
        [HM_TEXT_HSLA] = {0x1091cff18, 0x40, 0xff4fe06110012841},
        [HM_NODE_STYLE] = {0x105e987a0, 0x9c,  0x8de5ce92f50e181c},   // the whole function
        [HM_LINE] = {0x103ae5724, 0x40, 0x69e4d206d7ad91bd},
        [HM_LINE2] = {0x103ae55ac, 0x40, 0x6e47c288e0154dd3},
        [HM_STICKERS] = {0x106568bb0, 0x40, 0x0f94f13bba643f0f},
     },
     .start = {
        [HM_NAME] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [HM_LINE] = START(A64(0xd10303ff), A64(0x6d0723e9), A64(0xa9085ff8), A64(0xa90957f6)),   // sub sp, #0xc0; stp d9, d8 / x24, x23 / x22, x21
        [HM_LINE2] = START(A64(0xd102c3ff), A64(0x6d0623e9), A64(0xa9075ff8), A64(0xa90857f6)),   // sub sp, #0xb0; stp d9, d8 / x24, x23 / x22, x21
        [HM_STICKERS] = START(A64(0xd10183ff), A64(0xa90357f6), A64(0xa9044ff4), A64(0xa9057bfd)),   // sub sp, #0x60; stp x22, x21 / x20, x19 / x29, x30
     }},
#endif
    {0},
};
