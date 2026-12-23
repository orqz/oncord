// SPDX-License-Identifier: GPL-3.0-or-later
// UserMessagesPronouns: the author's name in a message header, and the functions that put a label
// after it. Every label plugin has the same rows.
//   NAME         the name producer (IRC_NAME in plugins/irc_colors/native.addr.h)
//   NODE_NEW, NODE_ADD, TEXT_SET, TEXT_HSLA   as in plugins/reply_timestamp/native.addr.h
//   NODE_STYLE   a node's style, as in plugins/in_app_notices/native.addr.h
//   LINE, LINE2  the two header line builders (chat_rows.h)
enum { UMP_NAME, UMP_NODE_NEW, UMP_NODE_ADD, UMP_TEXT_SET, UMP_TEXT_HSLA, UMP_NODE_STYLE, UMP_LINE, UMP_LINE2, UMP_NFN };
enum { UMP_NDATA };

static const struct native_build UMP_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [UMP_NAME]      = {0xe712526, 0x40, 0x2f30bd423b6ce8d7},   // (these: their start only)
        [UMP_NODE_NEW]  = {0x14fedf60, 0x40, 0xa73426692cefa81d},
        [UMP_NODE_ADD]  = {0x10946cc5, 0x40, 0x6580787bf9793818},
        [UMP_TEXT_SET]  = {0x1094708a, 0x40, 0x3f97a8198c2b950d},
        [UMP_TEXT_HSLA] = {0x13f9a722, 0x40, 0x9b075d1c2d9b4743},
        [UMP_NODE_STYLE] = {0xb1079c2,  0x7a,  0x0cbba21df3cd5971},   // the whole function
        [UMP_LINE] = {0xe713324, 0x40, 0xee9db2d12a774f4b},
        [UMP_LINE2] = {0xe71317a, 0x40, 0xb91ee04ba07ba254},
     },
     .start = {
        [UMP_NAME] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x98, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x298
        [UMP_LINE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x78),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x78
        [UMP_LINE2] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x68),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x68
     }},
    {"2.0.102170",
     .fn = {
        [UMP_NAME]      = {0xe712866, 0x40, 0x2f30bd423b6ce8d7},   // (these: their start only)
        [UMP_NODE_NEW]  = {0x14fee2a0, 0x40, 0xa73426692cefa81d},
        [UMP_NODE_ADD]  = {0x10947005, 0x40, 0x8632e6e6711bc43f},
        [UMP_TEXT_SET]  = {0x109473ca, 0x40, 0x3f97a8198c2b950d},
        [UMP_TEXT_HSLA] = {0x13f9aa62, 0x40, 0xede408d6b73a25b8},
        [UMP_NODE_STYLE] = {0xb107d02,  0x7a,  0xfbdeebf5bc4e650e},   // the whole function
        [UMP_LINE] = {0xe713664, 0x40, 0x11a53ee0bb1bbff3},
        [UMP_LINE2] = {0xe7134ba, 0x40, 0xa783932b56879c89},
     },
     .start = {
        [UMP_NAME] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x98, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x298
        [UMP_LINE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x78),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x78
        [UMP_LINE2] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x68),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x68
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [UMP_NAME]      = {0x5f09d35, 0x40, 0x6319c2d977aa87fa},   // (these: their start only)
        [UMP_NODE_NEW]  = {0xaf97d60, 0x40, 0x3bc2fe7ee96c7dc8},
        [UMP_NODE_ADD]  = {0x7726ae9, 0x40, 0x5e4bbf6f98442a78},
        [UMP_TEXT_SET]  = {0x772706e, 0x40, 0x7ef169944164316e},
        [UMP_TEXT_HSLA] = {0xa0600fb, 0x40, 0xb9f81fb719d00734},
        [UMP_NODE_STYLE] = {0x7947d3f,  0x7d,  0x3ae37d0a47d64b44},   // the whole function
        [UMP_LINE] = {0x5f0b874, 0x40, 0x99595709c8a401a0},
        [UMP_LINE2] = {0x5f0b5aa, 0x40, 0x99595709c8a401a0},
     },
     .start = {
        [UMP_NAME] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xe8, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x2e8
        [UMP_LINE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, rsi, rdi, rbx; sub rsp, 0xb8
        [UMP_LINE2] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, rsi, rdi, rbx; sub rsp, 0xb8
     }},
    {"2.0.102170",
     .fn = {
        [UMP_NAME]      = {0x5f09d35, 0x40, 0x6319c2d977aa87fa},   // (these: their start only)
        [UMP_NODE_NEW]  = {0xaf97d60, 0x40, 0x3bc2fe7ee96c7dc8},
        [UMP_NODE_ADD]  = {0x7726ae9, 0x40, 0x5e4bbf6f98442a78},
        [UMP_TEXT_SET]  = {0x772706e, 0x40, 0x7ef169944164316e},
        [UMP_TEXT_HSLA] = {0xa0600fb, 0x40, 0xb9f81fb719d00734},
        [UMP_NODE_STYLE] = {0x7947d3f,  0x7d,  0xd9200f3f07180cbc},   // the whole function
        [UMP_LINE] = {0x5f0b874, 0x40, 0x99595709c8a401a0},
        [UMP_LINE2] = {0x5f0b5aa, 0x40, 0x99595709c8a401a0},
     },
     .start = {
        [UMP_NAME] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xe8, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x2e8
        [UMP_LINE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, rsi, rdi, rbx; sub rsp, 0xb8
        [UMP_LINE2] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, rsi, rdi, rbx; sub rsp, 0xb8
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [UMP_NAME]      = {0x103ae4b88, 0x40, 0x898e4f4e5fc2d201},   // (these: their start only)
        [UMP_NODE_NEW]  = {0x109cec8a0, 0x40, 0x111ed971e538fa15},
        [UMP_NODE_ADD]  = {0x105d39c08, 0x40, 0xc912413243726f0f},
        [UMP_TEXT_SET]  = {0x1054f3fe4, 0x40, 0x9f74ed5e191cafef},
        [UMP_TEXT_HSLA] = {0x1091cff18, 0x40, 0xff4fe06110012841},
        [UMP_NODE_STYLE] = {0x105e987a0, 0x9c,  0x8de5ce92f50e181c},   // the whole function
        [UMP_LINE] = {0x103ae5724, 0x40, 0x69e4d206d7ad91bd},
        [UMP_LINE2] = {0x103ae55ac, 0x40, 0x6e47c288e0154dd3},
     },
     .start = {
        [UMP_NAME] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [UMP_LINE] = START(A64(0xd10303ff), A64(0x6d0723e9), A64(0xa9085ff8), A64(0xa90957f6)),   // sub sp, #0xc0; stp d9, d8 / x24, x23 / x22, x21
        [UMP_LINE2] = START(A64(0xd102c3ff), A64(0x6d0623e9), A64(0xa9075ff8), A64(0xa90857f6)),   // sub sp, #0xb0; stp d9, d8 / x24, x23 / x22, x21
     }},
    {"2.0.102170",
     .fn = {
        [UMP_NAME]      = {0x103ae4b88, 0x40, 0x898e4f4e5fc2d201},   // (these: their start only)
        [UMP_NODE_NEW]  = {0x109cec8a0, 0x40, 0x111ed971e538fa15},
        [UMP_NODE_ADD]  = {0x105d39c08, 0x40, 0xc912413243726f0f},
        [UMP_TEXT_SET]  = {0x1054f3fe4, 0x40, 0x9f74ed5e191cafef},
        [UMP_TEXT_HSLA] = {0x1091cff18, 0x40, 0xff4fe06110012841},
        [UMP_NODE_STYLE] = {0x105e987a0, 0x9c,  0xbd1174aff46e6498},   // the whole function
        [UMP_LINE] = {0x103ae5724, 0x40, 0xcc0f7a1a7dc5de15},
        [UMP_LINE2] = {0x103ae55ac, 0x40, 0x3c89fd09a1443a03},
     },
     .start = {
        [UMP_NAME] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [UMP_LINE] = START(A64(0xd10303ff), A64(0x6d0723e9), A64(0xa9085ff8), A64(0xa90957f6)),   // sub sp, #0xc0; stp d9, d8 / x24, x23 / x22, x21
        [UMP_LINE2] = START(A64(0xd102c3ff), A64(0x6d0623e9), A64(0xa9075ff8), A64(0xa90857f6)),   // sub sp, #0xb0; stp d9, d8 / x24, x23 / x22, x21
     }},
#endif
    {0},
};
