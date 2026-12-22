// SPDX-License-Identifier: GPL-3.0-or-later

enum { NU_VERDICT, NU_NFN };
enum { NU_NDATA };

static const struct native_build NU_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [NU_VERDICT] = {0x1a0d2400, 0x430, 0x296cc37726dd79be},    // the whole function
     },
     .patch = {
        {0x1a0d2423, FROM(0x84, 0xc0), TO(0x31, 0xc0)},    // blocked? test al, al -> xor eax, eax
        {0x1a0d24e1, FROM(0x84, 0xc0), TO(0x31, 0xc0)},    // ignored? test al, al -> xor eax, eax
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [NU_VERDICT] = {0xcd73120, 0x36f, 0x2fff5edeb77cb372},     // the whole function
     },
     .patch = {
        {0xcd7314f, FROM(0x84, 0xc0), TO(0x31, 0xc0)},     // blocked? test al, al -> xor eax, eax
        {0xcd731fc, FROM(0x84, 0xc0), TO(0x31, 0xc0)},     // ignored? test al, al -> xor eax, eax
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [NU_VERDICT] = {0x10e1d99b0, 0x560, 0x5d2191545c9db21f},   // the whole function
     },
     .patch = {
        {0x10e1d99e4, FROM(A64(0x36000420)), TO(A64(0x14000021))},  // blocked? tbz w0, #0, +0x84 -> b +0x84
        {0x10e1d9a74, FROM(A64(0x36000440)), TO(A64(0x14000022))},  // ignored? tbz w0, #0, +0x88 -> b +0x88
     }},
#endif
    {0},
};
