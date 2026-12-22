// SPDX-License-Identifier: GPL-3.0-or-later

enum { CS_GEOMETRY, CS_NFN };
enum { CS_NDATA };

static const struct native_build CS_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [CS_GEOMETRY] = {0x1548e500, 0x710, 0xdf262be48fe6195b},   // the whole function
     },
     .patch = {
        {0x1548e510, FROM(0x89, 0xd5), TO(0x31, 0xed)},           // mov ebp, edx -> xor ebp, ebp
     }},
#elif NATIVE_WINDOWS
    // status in r8: mov ebx, r8d; mov rsi, rcx; test r8b, r8b; sete dil; the
    // shape table reads bl.
    {"2.0.101989",
     .fn = {
        [CS_GEOMETRY] = {0xb2485b0, 0x804, 0xeaa3d6781fc159cb},    // the whole function
     },
     .patch = {
        {0xb248613, FROM(0x44, 0x89, 0xc3), TO(0x31, 0xdb, 0x90)},   // mov ebx, r8d -> xor ebx, ebx; nop
        {0xb248619, FROM(0x45, 0x84, 0xc0), TO(0x45, 0x31, 0xc0)},   // test r8b, r8b -> xor r8d, r8d (ZF set: online)
     }},
#elif NATIVE_MAC
    // status in w2: tst w2, #0xff (the online flag), mov x20, x2 (kept for
    // the shape table).
    {"2.0.101989",
     .fn = {
        [CS_GEOMETRY] = {0x10a0cae5c, 0x4c8, 0x11dbdf12a5cecaae},  // the whole function
     },
     .patch = {
        {0x10a0cae7c, FROM(A64(0x72001c5f)), TO(A64(0x72001fff))},   // tst w2, #0xff -> tst wzr, #0xff
        {0x10a0cae98, FROM(A64(0xaa0203f4)), TO(A64(0xaa1f03f4))},   // mov x20, x2 -> mov x20, xzr
     }},
#endif
    {0},
};
