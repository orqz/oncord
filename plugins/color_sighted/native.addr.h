// SPDX-License-Identifier: GPL-3.0-or-later

enum { CS_MARK, CS_GEOMETRY, CS_AVATAR, CS_NFN };
enum { CS_NDATA };

static const struct native_build CS_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [CS_MARK]     = {0x1550d6f0, 0x400, 0xa9a617bb24633891},   // the whole function
        [CS_AVATAR]   = {0x14eee990, 0x2680, 0xb61b9322e29b03d5},  // the whole function
        [CS_GEOMETRY] = {0x1548e500, 0x710, 0xdf262be48fe6195b},   // the whole function
     },
     .patch = {
        {0x1550d711, FROM(0x40, 0x0f, 0xb6, 0xc6), TO(0x31, 0xc0, 0x66, 0x90)},   // movzx eax, sil (then the table of shapes) -> xor eax, eax; nop
        {0x14eeff93, FROM(0x0f, 0xb6, 0xc0), TO(0x31, 0xc0, 0x90)},   // movzx eax, al (then the table of shapes) -> xor eax, eax; nop
        {0x1548e510, FROM(0x89, 0xd5), TO(0x31, 0xed)},           // mov ebp, edx -> xor ebp, ebp
     }},
#elif NATIVE_WINDOWS
    // status in r8: mov ebx, r8d; mov rsi, rcx; test r8b, r8b; sete dil; the
    // shape table reads bl.
    {"2.0.101989",
     .fn = {
        [CS_MARK]     = {0xb2bdb10, 0x4a5, 0xdd9a1b6ab17425a5},   // the whole function
        [CS_AVATAR]   = {0xa839220, 0x248a, 0x16c80d0c3c312f17},   // the whole function
        [CS_GEOMETRY] = {0xb2485b0, 0x804, 0xeaa3d6781fc159cb},    // the whole function
     },
     .patch = {
        {0xb2bdb6a, FROM(0x0f, 0xb6, 0xc2), TO(0x31, 0xc0, 0x90)},   // movzx eax, dl (then the table of shapes) -> xor eax, eax; nop
        {0xa83a951, FROM(0x0f, 0xb6, 0xc0), TO(0x31, 0xc0, 0x90)},   // movzx eax, al (then the table of shapes) -> xor eax, eax; nop
        {0xb248613, FROM(0x44, 0x89, 0xc3), TO(0x31, 0xdb, 0x90)},   // mov ebx, r8d -> xor ebx, ebx; nop
        {0xb248619, FROM(0x45, 0x84, 0xc0), TO(0x45, 0x31, 0xc0)},   // test r8b, r8b -> xor r8d, r8d (ZF set: online)
     }},
#elif NATIVE_MAC
    // status in w2: tst w2, #0xff (the online flag), mov x20, x2 (kept for
    // the shape table).
    {"2.0.101989",
     .fn = {
        [CS_MARK]     = {0x10a1199e4, 0x264, 0xd4c2c6ec744299b6},   // the whole function
        [CS_AVATAR]   = {0x1098e6dc0, 0x1c1c, 0x97398595c4b0db4e},  // the whole function
        [CS_GEOMETRY] = {0x10a0cae5c, 0x4c8, 0x11dbdf12a5cecaae},  // the whole function
     },
     .patch = {
        {0x10a119a0c, FROM(A64(0x12001c08)), TO(A64(0x2a1f03e8))},   // and w8, w0, #0xff (then compares) -> mov w8, wzr
        {0x1098e7bdc, FROM(A64(0x12001d08)), TO(A64(0x2a1f03e8))},   // and w8, w8, #0xff (then compares) -> mov w8, wzr
        {0x10a0cae7c, FROM(A64(0x72001c5f)), TO(A64(0x72001fff))},   // tst w2, #0xff -> tst wzr, #0xff
        {0x10a0cae98, FROM(A64(0xaa0203f4)), TO(A64(0xaa1f03f4))},   // mov x20, x2 -> mov x20, xzr
     }},
#endif
    {0},
};
