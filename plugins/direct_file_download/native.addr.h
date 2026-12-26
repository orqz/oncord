// SPDX-License-Identifier: GPL-3.0-or-later
// DirectFileDownload: DFD_HAND is OpenInApp's OIA_HAND (a test checks that they match).

enum { DFD_HAND, DFD_NFN };
enum { DFD_NDATA };

static const struct native_build DFD_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [DFD_HAND] = {0x1625bc10, 0x40, 0x71325d99ab5eb699},
     },
     .start = {
        [DFD_HAND] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x20, 0x44, 0x89, 0xc3),   // push r15, r14, r13, r12, rbx; sub rsp, 0x20; mov ebx, r8d
     }},
    {"2.0.102170",
     .fn = {
        [DFD_HAND] = {0x1625bf50, 0x40, 0x2fa609913d2e338b},
     },
     .start = {
        [DFD_HAND] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x20, 0x44, 0x89, 0xc3),   // push r15, r14, r13, r12, rbx; sub rsp, 0x20; mov ebx, r8d
     }},
    {"2.0.102204",
     .fn = {
        [DFD_HAND] = {0x162655a0, 0x40, 0x063faef4a19f0723},
     },
     .start = {
        [DFD_HAND] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x20, 0x44, 0x89, 0xc3),   // push r15, r14, r13, r12, rbx; sub rsp, 0x20; mov ebx, r8d
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [DFD_HAND] = {0xdcd8790, 0x40, 0x192a8e034e508243},
     },
     .start = {
        [DFD_HAND] = START(0x55, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x60, 0x48, 0x8d, 0x6c, 0x24, 0x60),   // push rbp, r14, rsi, rdi, rbx; sub rsp, 0x60; lea rbp, [rsp + 0x60]
     }},
    {"2.0.102170",
     .fn = {
        [DFD_HAND] = {0xdcf94b0, 0x40, 0x192a8e034e508243},
     },
     .start = {
        [DFD_HAND] = START(0x55, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x60, 0x48, 0x8d, 0x6c, 0x24, 0x60),   // push rbp, r14, rsi, rdi, rbx; sub rsp, 0x60; lea rbp, [rsp + 0x60]
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [DFD_HAND] = {0x10a6e057c, 0x40, 0xa3a2ef54796625ed},
     },
     .start = {
        [DFD_HAND] = START(A64(0xd10183ff), A64(0xa9025ff8), A64(0xa90357f6), A64(0xa9044ff4)),   // sub sp, sp, #0x60; stp x24, x23 / x22, x21 / x20, x19
     }},
    {"2.0.102170",
     .fn = {
        [DFD_HAND] = {0x10a6e057c, 0x40, 0xa3a2ef54796625ed},
     },
     .start = {
        [DFD_HAND] = START(A64(0xd10183ff), A64(0xa9025ff8), A64(0xa90357f6), A64(0xa9044ff4)),   // sub sp, sp, #0x60; stp x24, x23 / x22, x21 / x20, x19
     }},
#endif
    {0},
};
