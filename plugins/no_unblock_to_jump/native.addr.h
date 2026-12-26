// SPDX-License-Identifier: GPL-3.0-or-later
// NoUnblockToJump: where Phoenix decides whether a jump to a message is refused.

// NU_VERDICT, verdict(out, client, message) -> out (arm64: out in x8), writes a tagged word:
// 0x8000000000000000 lets the jump go on, ...01 refuses it because the author is blocked, ...02
// ignored; a likely spammer gets a third refusal, which stays.

// The first two come from two checks, each followed by `test al, al; je next` (arm64 `tbz w0, #0,
// next`). The patches answer "no": `xor eax, eax` sets ZF, so the je is taken, and the tbz becomes
// `b next`.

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
    {"2.0.102170",
     .fn = {
        [NU_VERDICT] = {0x1a0d2900, 0x430, 0x9f6a9ab69fa6b4df},    // the whole function
     },
     .patch = {
        {0x1a0d2923, FROM(0x84, 0xc0), TO(0x31, 0xc0)},    // blocked? test al, al -> xor eax, eax
        {0x1a0d29e1, FROM(0x84, 0xc0), TO(0x31, 0xc0)},    // ignored? test al, al -> xor eax, eax
     }},
    {"2.0.102204",
     .fn = {
        [NU_VERDICT] = {0x1a0db6d0, 0x430, 0x04703e18e7cc2578},    // the whole function
     },
     .patch = {
        {0x1a0db6f3, FROM(0x84, 0xc0), TO(0x31, 0xc0)},    // blocked? test al, al -> xor eax, eax
        {0x1a0db7b1, FROM(0x84, 0xc0), TO(0x31, 0xc0)},    // ignored? test al, al -> xor eax, eax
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
    {"2.0.102170",
     .fn = {
        [NU_VERDICT] = {0xcd74e90, 0x36f, 0x39833909b43e0ef6},     // the whole function
     },
     .patch = {
        {0xcd74ebf, FROM(0x84, 0xc0), TO(0x31, 0xc0)},     // blocked? test al, al -> xor eax, eax
        {0xcd74f6c, FROM(0x84, 0xc0), TO(0x31, 0xc0)},     // ignored? test al, al -> xor eax, eax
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
    {"2.0.102170",
     .fn = {
        [NU_VERDICT] = {0x10e1da3f0, 0x560, 0xbee81f0286cf5932},   // the whole function
     },
     .patch = {
        {0x10e1da424, FROM(A64(0x36000420)), TO(A64(0x14000021))},  // blocked? tbz w0, #0, +0x84 -> b +0x84
        {0x10e1da4b4, FROM(A64(0x36000440)), TO(A64(0x14000022))},  // ignored? tbz w0, #0, +0x88 -> b +0x88
     }},
#endif
    {0},
};
