// SPDX-License-Identifier: GPL-3.0-or-later
// NotificationVolume: Phoenix's sound player (discord-desktop-platform's sounds.rs).

// NV_PLAY takes (a, b, c, volume: f32, play: bool, d, e, f: u8); with the bool clear it drops the
// sound. To find it: the function logging "notification sound: playing" calls it last, the volume
// loaded from the sound's entry (+0x38). One C prototype (nv_play_fn) fits all three:
//   Linux    rdi, rsi, rdx, xmm0, rcx (tested first), r8, r9, [rsp+8]
//   Windows  rcx, rdx, r8, xmm3, then four stack slots (the bool first)
//   macOS    x0, x1, x2, s0, w3 (tbz first), x4, x5, x6

enum { NV_PLAY, NV_NFN };
enum { NV_NDATA };

static const struct native_build NV_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [NV_PLAY] = {0x134a1381, 0xf9, 0x1537d2d1d05d197c},   // the whole function
     },
     .start = {
        [NV_PLAY] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x00, 0x00, 0x00, 0x48, 0x89, 0xd3),   // push rbp, r15, r14, rbx; sub rsp, 0xa8; mov rbx, rdx
     }},
    {"2.0.102170",
     .fn = {
        [NV_PLAY] = {0x134a16c1, 0xf9, 0x0b81daea99ee54af},   // the whole function
     },
     .start = {
        [NV_PLAY] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x00, 0x00, 0x00, 0x48, 0x89, 0xd3),   // push rbp, r15, r14, rbx; sub rsp, 0xa8; mov rbx, rdx
     }},
    {"2.0.102204",
     .fn = {
        [NV_PLAY] = {0x134a7a01, 0xf9, 0xac7a2c8d23743d64},   // the whole function
     },
     .start = {
        [NV_PLAY] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x00, 0x00, 0x00, 0x48, 0x89, 0xd3),   // push rbp, r15, r14, rbx; sub rsp, 0xa8; mov rbx, rdx
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [NV_PLAY] = {0x9b7c214, 0xf8, 0x9c3dd0a70298a259},    // the whole function
     },
     .start = {
        [NV_PLAY] = START(0x55, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xf8, 0x00, 0x00, 0x00, 0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push rbp, rsi, rdi, rbx; sub rsp, 0xf8; lea rbp, [rsp+0x80]
     }},
    {"2.0.102170",
     .fn = {
        [NV_PLAY] = {0x9b7c214, 0xf8, 0x8e715f9ebefd4c36},    // the whole function
     },
     .start = {
        [NV_PLAY] = START(0x55, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xf8, 0x00, 0x00, 0x00, 0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push rbp, rsi, rdi, rbx; sub rsp, 0xf8; lea rbp, [rsp+0x80]
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [NV_PLAY] = {0x1084d2094, 0xfc, 0xd68699b852a9be65},  // the whole function
     },
     .start = {
        [NV_PLAY] = START(A64(0xd10383ff), A64(0x6d0a23e9), A64(0xa90b57f6), A64(0xa90c4ff4)),   // sub sp, sp, #0xe0; stp d9, d8 / x22, x21 / x20, x19
     }},
    {"2.0.102170",
     .fn = {
        [NV_PLAY] = {0x1084d20b8, 0xfc, 0xa25b71579d4a52c8},  // the whole function
     },
     .start = {
        [NV_PLAY] = START(A64(0xd10383ff), A64(0x6d0a23e9), A64(0xa90b57f6), A64(0xa90c4ff4)),   // sub sp, sp, #0xe0; stp d9, d8 / x22, x21 / x20, x19
     }},
#endif
    {0},
};
