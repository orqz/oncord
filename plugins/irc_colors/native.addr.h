// SPDX-License-Identifier: GPL-3.0-or-later
// IrcColors: where Phoenix makes the author's name of a message header. The MLR_ rows are
// member_list.h's, for the names in the member list.

// IRC_NAME, producer(id, name, ?, &Option<Hsla>, ...) -> node. The header builders of the display
// modes (two on each OS) load the element id template "\x0fheader-app-tag-\xc0", formatted with the
// message id. The first call each makes is to the producer, which only those two call. It takes 10
// words, no floats (Windows 4 + 6 on the stack, Linux 6 + 4, macOS 8 + 2).

#include "../../preload/native/member_list.h"

enum {
    IRC_NAME = MLR_WAIT + 1,   // MLR_WAIT is Linux only
    IRC_NFN
};
enum { IRC_NDATA };

static const struct native_build IRC_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [MLR_ROW] = {0xda7bc0a, 0x2fac, 0x2a2c68dfac468174},   // the whole function
        [MLR_ROW2] = {0xda7ebb6, 0x2fb2, 0xda8c8dfcca8a998b},   // the whole function
        [MLR_NAME] = {0xda88d2b, 0x2a9, 0xeb690cb6936a2cee},   // the whole function
        [MLR_NODE_NEW] = {0x14fedf60, 0x40, 0xa73426692cefa81d},
        [MLR_NODE_ADD] = {0x10946cc5, 0x40, 0x6580787bf9793818},
        [MLR_TEXT_SET] = {0x1094708a, 0x40, 0x3f97a8198c2b950d},
        [MLR_TEXT_HSLA] = {0x13f9a722, 0x40, 0x9b075d1c2d9b4743},
        [MLR_WAIT] = {0x189ef94a, 0x40, 0x7f5fe6232d446847},
        [IRC_NAME] = {0xe712526, 0x40, 0x2f30bd423b6ce8d7},   // its start only
     },
     .start = {
        [MLR_ROW] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x18, 0x08, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x818
        [MLR_ROW2] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x08, 0x08, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x808
        [MLR_NAME] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x80, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r12, rbx; sub rsp, 0x80
        [MLR_WAIT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp, r15, r14, rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
        [IRC_NAME] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x98, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x298
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [MLR_ROW] = {0xddd0640, 0x2f45, 0xb061b17923b155c1},   // the whole function
        [MLR_ROW2] = {0xddd6181, 0x2f35, 0xe72ce10e6c45aa74},   // the whole function
        [MLR_NAME] = {0xdde0ebd, 0x24a, 0x6022a512c178b039},   // the whole function
        [MLR_NODE_NEW] = {0xaf97d60, 0x40, 0x3bc2fe7ee96c7dc8},
        [MLR_NODE_ADD] = {0x7726ae9, 0x40, 0x5e4bbf6f98442a78},
        [MLR_TEXT_SET] = {0x772706e, 0x40, 0x7ef169944164316e},
        [MLR_TEXT_HSLA] = {0xa0600fb, 0x40, 0xb9f81fb719d00734},
        [MLR_WAIT] = NOT_HERE,   // Linux only
        [IRC_NAME] = {0x5f09d35, 0x40, 0x6319c2d977aa87fa},   // its start only
     },
     .start = {
        [MLR_ROW] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x18, 0x09, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x918
        [MLR_ROW2] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x09, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x908
        [MLR_NAME] = START(0x55, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xa0, 0x00, 0x00, 0x00, 0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push rbp, r14, rsi, rdi, rbx; sub rsp, 0xa0; lea rbp, [rsp + 0x80]
        [IRC_NAME] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xe8, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x2e8
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [MLR_ROW] = {0x102ba07b0, 0x2430, 0x4b9e6c10ad8b6d82},   // the whole function
        [MLR_ROW2] = {0x102ba2be0, 0x2450, 0x6278408787157a7a},   // the whole function
        [MLR_NAME] = {0x102bb0d24, 0x2a0, 0x0c4c18319ba54c54},   // the whole function
        [MLR_NODE_NEW] = {0x109cec8a0, 0x40, 0x111ed971e538fa15},
        [MLR_NODE_ADD] = {0x105d39c08, 0x40, 0xc912413243726f0f},
        [MLR_TEXT_SET] = {0x1054f3fe4, 0x40, 0x9f74ed5e191cafef},
        [MLR_TEXT_HSLA] = {0x1091cff18, 0x40, 0xff4fe06110012841},
        [MLR_WAIT] = NOT_HERE,   // Linux only
        [IRC_NAME] = {0x103ae4b88, 0x40, 0x898e4f4e5fc2d201},   // its start only
     },
     .start = {
        [MLR_ROW] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [MLR_ROW2] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // as above
        [MLR_NAME] = START(A64(0xd102c3ff), A64(0xa90857f6), A64(0xa9094ff4), A64(0xa90a7bfd)),   // sub sp, sp, #0xb0; stp x22, x21 / x20, x19 / x29, x30
        [IRC_NAME] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
     }},
#endif
    {0},
};
