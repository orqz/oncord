// SPDX-License-Identifier: GPL-3.0-or-later

enum { FNIT_EMOJI, FNIT_WHERE, FNIT_STICKER, FNIT_ALLOWED, FNIT_NFN };
enum { FNIT_NDATA };

#define FNIT_W_SERVER 0x00       // where, for emojis: 1 = the channel is in a server
#define FNIT_W_SERVER_ID 0x08
#define FNIT_W_EVERYWHERE 0x1a   // the account may use emojis outside their server
#define FNIT_W_ANIMATED 0x1b     // the account may use animated ones
#define FNIT_W_USE 0x1c

#define FNIT_E_ID 0x08           // an emoji
#define FNIT_E_ANIMATED 0x48

#define FNIT_SW_SERVER 0x10      // where, for stickers: 0 a DM, 1 a server, 2 no channel
#define FNIT_SW_SERVER_ID 0x18
#define FNIT_SW_STORE 0x20
#define FNIT_SW_CHANNEL 0x28
#define FNIT_SW_EVERYWHERE 0x30

#define FNIT_S_SERVER 0x10       // a sticker: 1 = it belongs to a server
#define FNIT_S_SERVER_ID 0x18
#define FNIT_S_ID 0x110
#define FNIT_S_FORMAT 0x11a      // 1 PNG, 2 APNG, 3 Lottie, 4 GIF

static const struct native_build FNIT_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [FNIT_EMOJI]   = {0x182b3e4c, 0x304, 0xd52a9f77a60f4755},   // the whole function, as are the others
        [FNIT_WHERE]   = {0x18289071, 0x133, 0xff2291bbbd353eb6},
        [FNIT_STICKER] = {0x1a0fe57b, 0x305, 0xbd2b85af77d3d3ae},   // behind the jump at 0x1a0fe575
        [FNIT_ALLOWED] = {0x1a04e3e0, 0x40, 0x4dfa82cf251fd19c},    // its start only
     },
     .start = {
        [FNIT_EMOJI]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xb8
        [FNIT_WHERE]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x28),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x28
        [FNIT_STICKER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x88, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x88
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [FNIT_EMOJI]   = {0xe87a71d, 0x2ec, 0x23a47c762b4057f0},
        [FNIT_WHERE]   = {0xe865fb5, 0xee, 0x008b49381982af65},
        [FNIT_STICKER] = {0xbe8f040, 0x2f4, 0xab88ccca3c27818f},
        [FNIT_ALLOWED] = {0xcce9f80, 0x40, 0x45701ed45166c808},     // its start only
     },
     .start = {
        [FNIT_EMOJI]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xe8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xe8
        [FNIT_WHERE]   = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xec, 0x28),   // push r15, r14, r13, r12, rsi, rdi, rbp, rbx; sub rsp, 0x28
        [FNIT_STICKER] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53, 0x48, 0x81, 0xec, 0x88, 0x00, 0x00, 0x00),   // push r15, r14, r13, r12, rsi, rdi, rbp, rbx; sub rsp, 0x88
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [FNIT_EMOJI]   = {0x10c6d4014, 0x2e4, 0x4e8f9f6c2420ee72},
        [FNIT_WHERE]   = {0x10c6be228, 0x10c, 0x739ee376d5cf549f},   // `out` comes in x8
        [FNIT_STICKER] = {0x10de7a020, 0x28c, 0x003fde1e33111031},   // behind the jump at 0x10de7a01c
        [FNIT_ALLOWED] = {0x10e162300, 0x40, 0x5f9f8ba013bc433b},    // its start only
     },
     .start = {
        [FNIT_EMOJI]   = START(A64(0xd10303ff), A64(0x6d0523e9), A64(0xa9066ffc), A64(0xa90767fa)),   // sub sp, sp, #0xc0; stp d9, d8; stp x28, x27; stp x26, x25
        [FNIT_WHERE]   = START(A64(0xd10183ff), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // sub sp, sp, #0x60; stp x26, x25; stp x24, x23; stp x22, x21
        [FNIT_STICKER] = START(A64(0xd10243ff), A64(0x6d0223e9), A64(0xa9036ffc), A64(0xa90467fa)),   // sub sp, sp, #0x90; stp d9, d8; stp x28, x27; stp x26, x25
     }},
#endif
    {0},
};
