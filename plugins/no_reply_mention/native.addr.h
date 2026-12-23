// SPDX-License-Identifier: GPL-3.0-or-later

enum { NRM_START, NRM_NFN };
enum { NRM_NDATA };

static const struct native_build NRM_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [NRM_START] = {0xea49aba, 0x40, 0x7c88a502da86af16},
     },
     .start = {
        [NRM_START] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xb8
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [NRM_START] = {0x6172b34, 0x40, 0x51f53bad49bd19a5},
     },
     .start = {
        [NRM_START] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xe0, 0x00, 0x00, 0x00),   // push r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xe0
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [NRM_START] = {0x103c8edd8, 0x40, 0x98376eaed73f979d},
     },
     .start = {
        [NRM_START] = START(A64(0xd103c3ff), A64(0xa90b5ff8), A64(0xa90c57f6), A64(0xa90d4ff4)),   // sub sp, sp, #0xf0; stp x24, x23 / x22, x21 / x20, x19
     }},
#endif
    {0},
};
