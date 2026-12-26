// SPDX-License-Identifier: GPL-3.0-or-later
// ColorSighted: where a status mark gets its shape. Status: 0 online, 1 idle, 2 do not disturb, 3
// offline, 4 streaming. The colour is chosen elsewhere.

// CS_MARK      the mark on gpui's avatars (avatar_status.rs), (status, phone, size f32) -> its
//              path. To find it: the function that has the VR mark's svg path ("M8.46 8.64a1 1
//              ...") calls it for every other mark.
// CS_GEOMETRY  the same marks as numbers, for turning one into another ("status-morph"). To find
//              it: panic Locations at lines 836 and 838 of avatar_status.rs. It tests the status at
//              its start and keeps it for a jump table; the patches zero both.
// CS_AVATAR    leyline's avatars: online is a round box, every other status a picture. To find it:
//              the only function that loads the idle, dnd, offline and streaming names. The phone,
//              VR and typing marks branch off before the patch.

enum { CS_MARK, CS_GEOMETRY, CS_AVATAR, CS_NFN };
enum { CS_NDATA };

static const struct native_build CS_BUILDS[] = {
#if NATIVE_LINUX
    // status in edx, kept in ebp for the test and the shape table (movzx eax, bpl at 0x1548e964).
    // edx isn't read again before it's overwritten.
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
    {"2.0.102170",
     .fn = {
        [CS_MARK]     = {0x1550da30, 0x400, 0x29a2deb3e39bb736},   // the whole function
        [CS_AVATAR]   = {0x14eeecd0, 0x2680, 0x38a667e46d539fc9},  // the whole function
        [CS_GEOMETRY] = {0x1548e840, 0x710, 0xe1d3a649450a5111},   // the whole function
     },
     .patch = {
        {0x1550da51, FROM(0x40, 0x0f, 0xb6, 0xc6), TO(0x31, 0xc0, 0x66, 0x90)},   // movzx eax, sil (then the table of shapes) -> xor eax, eax; nop
        {0x14ef02d3, FROM(0x0f, 0xb6, 0xc0), TO(0x31, 0xc0, 0x90)},   // movzx eax, al (then the table of shapes) -> xor eax, eax; nop
        {0x1548e850, FROM(0x89, 0xd5), TO(0x31, 0xed)},           // mov ebp, edx -> xor ebp, ebp
     }},
    {"2.0.102204",
     .fn = {
        [CS_MARK]     = {0x15517080, 0x400, 0xfb808ec653e8dc94},   // the whole function
        [CS_AVATAR]   = {0x14ef8320, 0x2680, 0xf133d013dd6d4484},  // the whole function
        [CS_GEOMETRY] = {0x15497e90, 0x710, 0x6c56c75d73bfac37},   // the whole function
     },
     .patch = {
        {0x155170a1, FROM(0x40, 0x0f, 0xb6, 0xc6), TO(0x31, 0xc0, 0x66, 0x90)},   // movzx eax, sil (then the table of shapes) -> xor eax, eax; nop
        {0x14ef9923, FROM(0x0f, 0xb6, 0xc0), TO(0x31, 0xc0, 0x90)},   // movzx eax, al (then the table of shapes) -> xor eax, eax; nop
        {0x15497ea0, FROM(0x89, 0xd5), TO(0x31, 0xed)},           // mov ebp, edx -> xor ebp, ebp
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
    {"2.0.102170",
     .fn = {
        [CS_MARK]     = {0xb2bdb10, 0x4a5, 0x179a5d9733a3d05c},   // the whole function
        [CS_AVATAR]   = {0xa839220, 0x248a, 0xf95c8454125eded6},   // the whole function
        [CS_GEOMETRY] = {0xb2485b0, 0x804, 0xa55e0833e6390514},    // the whole function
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
    {"2.0.102170",
     .fn = {
        [CS_MARK]     = {0x10a1199e4, 0x264, 0x21c69bc83fb7b3f1},   // the whole function
        [CS_AVATAR]   = {0x1098e6dc0, 0x1c1c, 0x21eab831f1557ee7},  // the whole function
        [CS_GEOMETRY] = {0x10a0cae5c, 0x4c8, 0x03d0a1a6e0300e9e},  // the whole function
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
