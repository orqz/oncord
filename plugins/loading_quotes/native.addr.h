// SPDX-License-Identifier: GPL-3.0-or-later

enum { LQ_TIP, LQ_NFN };
enum { LQ_NDATA };

static const struct native_build LQ_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [LQ_TIP] = {0x11a0ebc5, 0x40, 0xb58d8f7a799d71e4},
     },
     .start = {
        [LQ_TIP] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xe0, 0x00, 0x00, 0x00),   // push r15, r14, r13, r12, rbx; sub rsp, 0xe0
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [LQ_TIP] = {0x8802e34, 0x40, 0xe81d7bffc82999e6},
     },
     .start = {
        [LQ_TIP] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x18, 0x01, 0x00, 0x00),   // push rbp, r15, r14, rsi, rdi, rbx; sub rsp, 0x118
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [LQ_TIP] = {0x106e127f4, 0x40, 0x940ac743abcab6e3},
     },
     .start = {
        [LQ_TIP] = START(A64(0xd10443ff), A64(0xa90d5ff8), A64(0xa90e57f6), A64(0xa90f4ff4)),   // sub sp, sp, #0x110; stp x24, x23 / x22, x21 / x20, x19
     }},
#endif
    {0},
};
