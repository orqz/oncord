// SPDX-License-Identifier: GPL-3.0-or-later
// DontRoundMyTimestamps: where Phoenix rounds relative timestamps (crates/intl/src/relative.rs).
// phoecord patches the same spots.

// DRMT_RELATIVE(seconds) picks the unit and count, with six calls to round(). DRMT_NEXT(seconds)
// returns how long until the label changes, round(x / unit) + 0.5 units. round() becomes floor(),
// and the 0.5 becomes 1.0, so the label refreshes when the count changes.

// To find DRMT_NEXT: the only one in that file where 0.5 is added after a round (x86-64 `call
// round`, `addsd xmm0, [rip+...]`; arm64 `frinta`, `fmov` #0.5). Its first call is DRMT_RELATIVE.

// DRMT_FLOOR and DRMT_ONE (the 1.0) are x86-64 only: arm64 has both inline
enum { DRMT_RELATIVE, DRMT_NEXT, DRMT_NFN, DRMT_FLOOR = DRMT_NFN };
enum { DRMT_NDATA, DRMT_ONE = DRMT_NDATA };

static const struct native_build DRMT_BUILDS[] = {
#if NATIVE_LINUX
    // round and floor are compiler-builtins', called through GOT slots: round's 0x1b54f218 ->
    // 0xaeca740, floor's 0x1b54ed90 -> 0xaec0250 (ceil is 0xaec01d0). DRMT_RELATIVE loads round's
    // slot once into r14.
    {"2.0.101989",
     .fn = {
        [DRMT_RELATIVE] = {0x1aa91100, 0x210, 0x52f6883edb82c5c6},   // the whole function
        [DRMT_NEXT]     = {0x1aa92a80, 0x10d, 0x26847576228be220},   // the whole function
        [DRMT_FLOOR]    = {0xaec0250,  0x40,  0x6fc218d4b41bb4d8},
     },
     .data = {
        [DRMT_ONE]      = {0x192c908,  0x8,   0xaab1693229ba1db8},   // 1.0 (rodata, beside the 0.5)
     },
     .patch = {
        {0x1aa9113e, FROM(0x4c, 0x8b, 0x35, 0xd3, 0xe0, 0xab, 0x00), TO(0x4c, 0x8b, 0x35, 0x4b, 0xdc, 0xab, 0x00)},   // mov r14, [round's slot] -> floor's
        {0x1aa92aec, FROM(0xff, 0x15, 0x26, 0xc7, 0xab, 0x00), TO(0xff, 0x15, 0x9e, 0xc2, 0xab, 0x00)},               // call [round's slot] -> floor's
        {0x1aa92af2, FROM(0xf2, 0x0f, 0x58, 0x05, 0x46, 0xb3, 0xe9, 0xe6), TO(0xf2, 0x0f, 0x58, 0x05, 0x0e, 0x9e, 0xe9, 0xe6)},   // addsd xmm0, [0.5] -> [1.0]
     }},
#elif NATIVE_WINDOWS
    // round 0x13779670 and floor 0x13770d90 (roundsd with immediate 9), called with e8 rel32. ceil
    // is 0x13770d70 (immediate 10).
    {"2.0.101989",
     .fn = {
        [DRMT_RELATIVE] = {0xf790ef5,  0x264, 0x5b122f231e9e31eb},   // the whole function
        [DRMT_NEXT]     = {0xf792a8a,  0x111, 0x76de8d8d4cad1556},   // the whole function
        [DRMT_FLOOR]    = {0x13770d90, 0x12,  0x1560e860fa51c46e},   // cmp [isa], 2; jge sse41; jmp generic
     },
     .data = {
        [DRMT_ONE]      = {0x1426df78, 0x8,   0xaab1693229ba1db8},   // 1.0 (.rdata, the nearest to the 0.5)
     },
     .patch = {
        {0xf790f6d, FROM(0xe8, 0xfe, 0x86, 0xfe, 0x03), TO(0xe8, 0x1e, 0xfe, 0xfd, 0x03)},   // call round -> call floor
        {0xf790f7f, FROM(0xe8, 0xec, 0x86, 0xfe, 0x03), TO(0xe8, 0x0c, 0xfe, 0xfd, 0x03)},
        {0xf790f95, FROM(0xe8, 0xd6, 0x86, 0xfe, 0x03), TO(0xe8, 0xf6, 0xfd, 0xfd, 0x03)},
        {0xf790fab, FROM(0xe8, 0xc0, 0x86, 0xfe, 0x03), TO(0xe8, 0xe0, 0xfd, 0xfd, 0x03)},
        {0xf790fc8, FROM(0xe8, 0xa3, 0x86, 0xfe, 0x03), TO(0xe8, 0xc3, 0xfd, 0xfd, 0x03)},
        {0xf790fde, FROM(0xe8, 0x8d, 0x86, 0xfe, 0x03), TO(0xe8, 0xad, 0xfd, 0xfd, 0x03)},
        {0xf792af3, FROM(0xe8, 0x78, 0x6b, 0xfe, 0x03), TO(0xe8, 0x98, 0xe2, 0xfd, 0x03)},   // DRMT_NEXT's
        {0xf792af8, FROM(0xf2, 0x0f, 0x58, 0x05, 0xb8, 0xff, 0xa7, 0x04), TO(0xf2, 0x0f, 0x58, 0x05, 0x78, 0xb4, 0xad, 0x04)},   // addsd xmm0, [0.5] -> [1.0]
     }},
#elif NATIVE_MAC
    // round is inline: frinta; floor is frintm with the same registers. fmov d2, #0.5 -> #1.0.
    {"2.0.101989",
     .fn = {
        [DRMT_RELATIVE] = {0x10ea1a1a4, 0x188, 0x37f9295ad4925915},  // the whole function
        [DRMT_NEXT]     = {0x10ea1b698, 0xb0,  0x9f596579b703782f},  // the whole function
     },
     .patch = {
        {0x10ea1a1cc, FROM(A64(0x1e664002)), TO(A64(0x1e654002))},   // frinta d2, d0 -> frintm
        {0x10ea1a200, FROM(A64(0x1e664042)), TO(A64(0x1e654042))},
        {0x10ea1a240, FROM(A64(0x1e664021)), TO(A64(0x1e654021))},
        {0x10ea1a284, FROM(A64(0x1e664020)), TO(A64(0x1e654020))},
        {0x10ea1a2d4, FROM(A64(0x1e664020)), TO(A64(0x1e654020))},
        {0x10ea1a308, FROM(A64(0x1e664000)), TO(A64(0x1e654000))},
        {0x10ea1b6e8, FROM(A64(0x1e664021)), TO(A64(0x1e654021))},   // DRMT_NEXT's frinta d1, d1
        {0x10ea1b6ec, FROM(A64(0x1e6c1002)), TO(A64(0x1e6e1002))},   // fmov d2, #0.5 -> #1.0
     }},
#endif
    {0},
};
