// SPDX-License-Identifier: GPL-3.0-or-later
// SecretRingToneEnabler: Phoenix's ringtone picker (discord-desktop-platform's sounds.rs).

// SR_PICK, the one function loading "call_ringing_beat". In the normal season it tests a random u64
// for a multiple of 1000 (multiply by the inverse of 125, rotate right 3, compare with
// 0x4189374bc6a7f0; x86-64 `jae`, arm64 `b.hs` to the plain "call_ringing"). The patch removes that
// branch. Bit 32 then picks "call_ringing_beat" or "call_ringing_snow_halation". The Halloween and
// winter tones are left.

// SR_SNOW (onlySnow) takes the bit as 1. x86-64: the `shr rcx, 0x20` that gets it becomes `xor ecx,
// ecx; inc ecx`, and the cmove to the beat a nop. arm64: both csels take the snow side.

enum { SR_PICK, SR_NFN };
enum { SR_NDATA };

// Applied after SR_BUILDS' patch when onlySnow is on at start. Has to come before
// SR_BUILDS: tests/check_native.py reads the last #if chain as the table. These
// addresses lie inside SR_PICK, which is checked whole.
static const struct native_patch SR_SNOW[] = {
#if NATIVE_LINUX
    {0x134a2342, FROM(0x48, 0xc1, 0xe9, 0x20), TO(0x31, 0xc9, 0xff, 0xc1)},   // shr rcx, 0x20 -> xor ecx, ecx; inc ecx
    {0x134a235c, FROM(0x4c, 0x0f, 0x44, 0xf0), TO(0x0f, 0x1f, 0x40, 0x00)},   // cmove r14, rax (the beat) -> nop
#elif NATIVE_WINDOWS
    {0x9b7d057, FROM(0x48, 0xc1, 0xe9, 0x20), TO(0x31, 0xc9, 0xff, 0xc1)},    // shr rcx, 0x20 -> xor ecx, ecx; inc ecx
    {0x9b7d071, FROM(0x48, 0x0f, 0x44, 0xd8), TO(0x0f, 0x1f, 0x40, 0x00)},    // cmove rbx, rax (the beat) -> nop
#elif NATIVE_MAC
    {0x1084d2c40, FROM(A64(0x9a880135)), TO(A64(0xaa0803f5))},   // csel x21, x9, x8, eq -> mov x21, x8 (26)
    {0x1084d2c54, FROM(A64(0x9a880134)), TO(A64(0xaa0803f4))},   // csel x20, x9, x8, eq -> mov x20, x8 (snow)
#endif
    {0},
};

static const struct native_build SR_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [SR_PICK] = {0x134a204c, 0x390, 0x9cacb8dd7514dc4c},   // the whole function
     },
     .patch = {
        {0x134a2330, FROM(0x73, 0x4c), TO(0x66, 0x90)},     // jae call_ringing -> nop
     }},
    {"2.0.102170",
     .fn = {
        [SR_PICK] = {0x134a238c, 0x390, 0x49da3507be5c0b99},   // the whole function
     },
     .patch = {
        {0x134a2670, FROM(0x73, 0x4c), TO(0x66, 0x90)},     // jae call_ringing -> nop
     }},
    {"2.0.102204",
     .fn = {
        [SR_PICK] = {0x134a86cc, 0x390, 0x71bc0d7eb06b2e78},   // the whole function
     },
     .patch = {
        {0x134a89b0, FROM(0x73, 0x4c), TO(0x66, 0x90)},     // jae call_ringing -> nop
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [SR_PICK] = {0x9b7cd40, 0x36c, 0x0b8ef26ff2ba1c92},    // the whole function
     },
     .patch = {
        {0x9b7d045, FROM(0x73, 0x4c), TO(0x66, 0x90)},      // jae call_ringing -> nop
     }},
    {"2.0.102170",
     .fn = {
        [SR_PICK] = {0x9b7cd40, 0x36c, 0xf7437e4e0e73d934},    // the whole function
     },
     .patch = {
        {0x9b7d045, FROM(0x73, 0x4c), TO(0x66, 0x90)},      // jae call_ringing -> nop
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [SR_PICK] = {0x1084d2970, 0x378, 0xa91e9c1112ccbcd4},  // the whole function
     },
     .patch = {
        {0x1084d2c30, FROM(A64(0x540001c2)), TO(A64(0xd503201f))},   // b.hs call_ringing -> nop
     }},
    {"2.0.102170",
     .fn = {
        [SR_PICK] = {0x1084d2994, 0x378, 0xfe9d5c170714ec95},  // the whole function
     },
     .patch = {
        {0x1084d2c54, FROM(A64(0x540001c2)), TO(A64(0xd503201f))},   // b.hs call_ringing -> nop
     }},
#endif
    {0},
};
