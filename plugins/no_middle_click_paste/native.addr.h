// SPDX-License-Identifier: GPL-3.0-or-later

enum { NMCP_READ_PRIMARY, NMCP_NFN };
enum { NMCP_NDATA };

static const struct native_build NMCP_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [NMCP_READ_PRIMARY] = {0x16697bc0, 0x30, 0x8c018c2a8f958625},   // the whole function (and its int3 padding)
     },
     .start = {
        [NMCP_READ_PRIMARY] = START(0x48, 0x8b, 0x86, 0x00, 0x03, 0x00, 0x00, 0x48, 0x8b, 0x8e, 0x08, 0x03, 0x00, 0x00),   // mov rax, [rsi + 0x300]; mov rcx, [rsi + 0x308]
     }},
#endif
    {0},
};
