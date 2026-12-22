// SPDX-License-Identifier: GPL-3.0-or-later

enum { OIA_HAND, OIA_NFN };
enum { OIA_NDATA };

static const struct native_build OIA_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [OIA_HAND] = {0x1625bc10, 0x40, 0x71325d99ab5eb699},
     },
     .start = {
        [OIA_HAND] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x20, 0x44, 0x89, 0xc3),   // push r15, r14, r13, r12, rbx; sub rsp, 0x20; mov ebx, r8d
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [OIA_HAND] = {0xdcd8790, 0x40, 0x192a8e034e508243},
     },
     .start = {
        [OIA_HAND] = START(0x55, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x60, 0x48, 0x8d, 0x6c, 0x24, 0x60),   // push rbp, r14, rsi, rdi, rbx; sub rsp, 0x60; lea rbp, [rsp + 0x60]
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [OIA_HAND] = {0x10a6e057c, 0x40, 0xa3a2ef54796625ed},
     },
     .start = {
        [OIA_HAND] = START(A64(0xd10183ff), A64(0xa9025ff8), A64(0xa90357f6), A64(0xa9044ff4)),   // sub sp, sp, #0x60; stp x24, x23 / x22, x21 / x20, x19
     }},
#endif
    {0},
};
