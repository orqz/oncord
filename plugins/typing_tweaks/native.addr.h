// SPDX-License-Identifier: GPL-3.0-or-later

enum { TT_TEXT, TT_NFN };
enum { TT_NDATA };

static const struct native_build TT_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [TT_TEXT] = {0x162e2c60, 0x130, 0xf7b2984afa8ddd59},   // whole
     },
     .start = {
        [TT_TEXT] = START(0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x60, 0x48, 0x89, 0xfb, 0x48, 0x8d, 0x42, 0xff),   // push r15; push r14; push rbx; sub rsp, 0x60; mov rbx, rdi; lea rax, [rdx - 1]
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [TT_TEXT] = {0xf484e30, 0x12a, 0xb5c8ae480a68904e},    // whole
     },
     .start = {
        [TT_TEXT] = START(0x55, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x98, 0x00, 0x00, 0x00, 0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push rbp; push rsi; push rdi; push rbx; sub rsp, 0x98; lea rbp, [rsp + 0x80]
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [TT_TEXT] = {0x10a7e4ef8, 0x154, 0xde621adf8f96e0de},  // whole
     },
     .start = {
        [TT_TEXT] = START(A64(0xd10243ff), A64(0xa90657f6), A64(0xa9074ff4), A64(0xa9087bfd)),   // sub sp, sp, #0x90; stp x22, x21 / x20, x19 / x29, x30
     }},
#endif
    {0},
};
