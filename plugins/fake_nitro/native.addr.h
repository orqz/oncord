// SPDX-License-Identifier: GPL-3.0-or-later
// FakeNitro: where Phoenix decides whether you may use an emoji or a sticker.

// FNIT_EMOJI    (where, server, roles, nroles, emoji) -> u8, for the picker, the suggestions, a
//               click and a typed ":name:": 0xff usable, 0 not allowed here, 1 its server lost it,
//               2 needs Nitro, 3 not for this place, 4 and 5 for a server subscription
// FNIT_WHERE    (out, store, channel, use) fills `where`. use: 0 a reaction, 1 a status, 3 a
//               message.
// FNIT_STICKER  (where, sticker) -> u8: 0 usable, 1 needs Nitro, 2 not here, 3 its server lost it
// FNIT_ALLOWED  (store, channel) -> your permissions there, as Discord's bits

// FNIT_STICKER starts with a jump back out (Linux, macOS), which can't be moved. The hook goes
// right behind it, where registers and stack are as at the start.

// To find them: FNIT_EMOJI is the only function that reads bytes 0x48, 0x49 and 0x4a of one struct
// and compares (byte 0x1c of another, or 2) with 0xe. FNIT_WHERE is called right before it, stores
// that byte 0x1c, calls FNIT_ALLOWED and keeps bit 18 of it. FNIT_STICKER reads the bytes 0x119 and
// 0x118 of a sticker and 0x30 and 0x31 of its other argument. The offsets are the same on every OS.

// FNIT_PREP     MA_PREP of mention_avatars/native.addr.h, with its two sites on Windows
// FNIT_WALK     MA_WALK, the whole function: it proves how a message's text is laid out (native.links.h). Both aren't
//               needed for sending. Without them links stay links.

enum { FNIT_EMOJI, FNIT_WHERE, FNIT_STICKER, FNIT_ALLOWED, FNIT_NFN, FNIT_PREP = FNIT_NFN, FNIT_WALK };
enum { FNIT_NDATA, FNIT_D_SITE1 = FNIT_NDATA, FNIT_D_SITE2 };   // the sites: Windows only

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
        [FNIT_PREP]    = {0x1274dc5f, 0x40,   0x5b3ed890a3c70748},
        [FNIT_WALK]    = {0x12757604, 0x3d3f, 0xab7835112d540921},
     },
     .start = {
        [FNIT_EMOJI]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xb8
        [FNIT_WHERE]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x28),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x28
        [FNIT_STICKER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x88, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x88
        [FNIT_PREP]    = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x78, 0x4c, 0x89, 0xc8),   // push r15, r14, r12, rbx; sub rsp, 0x78; mov rax, r9
     }},
    {"2.0.102170",
     .fn = {
        [FNIT_EMOJI]   = {0x182b436c, 0x304, 0xb1774ef9ce4d7f42},   // the whole function, as are the others
        [FNIT_WHERE]   = {0x18289591, 0x133, 0x550b6b9bfcaf8e56},
        [FNIT_STICKER] = {0x1a0fea7b, 0x305, 0x01ea6712be299e5e},
        [FNIT_ALLOWED] = {0x1a04e8e0, 0x40, 0x4dfa82cf251fd19c},    // its start only
        [FNIT_PREP]    = {0x1274df9f, 0x40,   0x5b3ed890a3c70748},
        [FNIT_WALK]    = {0x12757944, 0x3d3f, 0xa8730f56c18ec9cc},
     },
     .start = {
        [FNIT_EMOJI]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xb8
        [FNIT_WHERE]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x28),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x28
        [FNIT_STICKER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x88, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x88
        [FNIT_PREP]    = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x78, 0x4c, 0x89, 0xc8),   // push r15, r14, r12, rbx; sub rsp, 0x78; mov rax, r9
     }},
    {"2.0.102204",
     .fn = {
        [FNIT_EMOJI]   = {0x182bd9ac, 0x304, 0x8c2020eaf879dd78},   // the whole function, as are the others
        [FNIT_WHERE]   = {0x18292bd1, 0x133, 0xf2fd2503542b7792},
        [FNIT_STICKER] = {0x1a10784b, 0x305, 0xce77f63c2e911ce9},
        [FNIT_ALLOWED] = {0x1a0576b0, 0x40, 0x34cad3fba94cefae},    // its start only
        [FNIT_PREP]    = {0x127542df, 0x40,   0x5b3ed890a3c70748},
        [FNIT_WALK]    = {0x1275dc84, 0x3d3f, 0xaf4bb3635bac6dc9},
     },
     .start = {
        [FNIT_EMOJI]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xb8
        [FNIT_WHERE]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x28),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x28
        [FNIT_STICKER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x88, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x88
        [FNIT_PREP]    = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x78, 0x4c, 0x89, 0xc8),   // push r15, r14, r12, rbx; sub rsp, 0x78; mov rax, r9
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [FNIT_EMOJI]   = {0xe87a71d, 0x2ec, 0x23a47c762b4057f0},
        [FNIT_WHERE]   = {0xe865fb5, 0xee, 0x008b49381982af65},
        [FNIT_STICKER] = {0xbe8f040, 0x2f4, 0xab88ccca3c27818f},
        [FNIT_ALLOWED] = {0xcce9f80, 0x40, 0x45701ed45166c808},     // its start only
        [FNIT_PREP]    = {0xdb68305,  0x40,   0x10656125fd2efad7},
        [FNIT_WALK]    = {0xe0672d5,  0x3d00, 0x7fbe7541b0a87910},
     },
     .start = {
        [FNIT_EMOJI]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xe8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xe8
        [FNIT_WHERE]   = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xec, 0x28),   // push r15, r14, r13, r12, rsi, rdi, rbp, rbx; sub rsp, 0x28
        [FNIT_STICKER] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53, 0x48, 0x81, 0xec, 0x88, 0x00, 0x00, 0x00),   // push r15, r14, r13, r12, rsi, rdi, rbp, rbx; sub rsp, 0x88
        [FNIT_PREP]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x01, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x1a8
     },
     .data = {
        [FNIT_D_SITE1] = {0xdb73ace, 0x5, 0xdd69d5312bedeb13},
        [FNIT_D_SITE2] = {0xdb73b50, 0x5, 0x43df526d09ee100c},
     }},
    {"2.0.102170",
     .fn = {
        [FNIT_EMOJI]   = {0xe89b36d, 0x2ec, 0x7d8fd8513c002ba6},
        [FNIT_WHERE]   = {0xe886c05, 0xee, 0xbc0367cff1dcbe4a},
        [FNIT_STICKER] = {0xbe8f040, 0x2f4, 0xcf4a814c09ea82fb},
        [FNIT_ALLOWED] = {0xccebcf0, 0x40, 0x45701ed45166c808},     // its start only
        [FNIT_PREP]    = {0xdb72be5,  0x40,   0x10656125fd2efad7},
        [FNIT_WALK]    = {0xe087ff5,  0x3d00, 0x01ff0d77d2571211},
     },
     .start = {
        [FNIT_EMOJI]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xe8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xe8
        [FNIT_WHERE]   = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xec, 0x28),   // push r15, r14, r13, r12, rsi, rdi, rbp, rbx; sub rsp, 0x28
        [FNIT_STICKER] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53, 0x48, 0x81, 0xec, 0x88, 0x00, 0x00, 0x00),   // push r15, r14, r13, r12, rsi, rdi, rbp, rbx; sub rsp, 0x88
        [FNIT_PREP]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x01, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x1a8
     },
     .data = {
        [FNIT_D_SITE1] = {0xdb7e3ae, 0x5, 0xdd69d5312bedeb13},
        [FNIT_D_SITE2] = {0xdb7e430, 0x5, 0x43df526d09ee100c},
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [FNIT_EMOJI]   = {0x10c6d4014, 0x2e4, 0x4e8f9f6c2420ee72},
        [FNIT_WHERE]   = {0x10c6be228, 0x10c, 0x739ee376d5cf549f},   // `out` comes in x8
        [FNIT_STICKER] = {0x10de7a020, 0x28c, 0x003fde1e33111031},   // behind the jump at 0x10de7a01c
        [FNIT_ALLOWED] = {0x10e162300, 0x40, 0x5f9f8ba013bc433b},    // its start only
        [FNIT_PREP]    = {0x107b0d21c, 0x40,   0x1d7f77b72d502696},
        [FNIT_WALK]    = {0x107ae8a14, 0x2d7c, 0x0a47b53bb1c2dae1},
     },
     .start = {
        [FNIT_EMOJI]   = START(A64(0xd10303ff), A64(0x6d0523e9), A64(0xa9066ffc), A64(0xa90767fa)),   // sub sp, sp, #0xc0; stp d9, d8; stp x28, x27; stp x26, x25
        [FNIT_WHERE]   = START(A64(0xd10183ff), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // sub sp, sp, #0x60; stp x26, x25; stp x24, x23; stp x22, x21
        [FNIT_STICKER] = START(A64(0xd10243ff), A64(0x6d0223e9), A64(0xa9036ffc), A64(0xa90467fa)),   // sub sp, sp, #0x90; stp d9, d8; stp x28, x27; stp x26, x25
        [FNIT_PREP]    = START(A64(0xd10203ff), A64(0xa90557f6), A64(0xa9064ff4), A64(0xa9077bfd)),   // sub sp, sp, #0x80; stp x22, x21 / x20, x19 / x29, x30
     }},
    {"2.0.102170",
     .fn = {
        [FNIT_EMOJI]   = {0x10c6d4a54, 0x2e4, 0xe375d864e63098d2},
        [FNIT_WHERE]   = {0x10c6bec68, 0x10c, 0x739ee376d5cf549f},   // `out` comes in x8
        [FNIT_STICKER] = {0x10de7aa60, 0x28c, 0xae9388664dfbfd9e},
        [FNIT_ALLOWED] = {0x10e162d40, 0x40, 0x5f9f8ba013bc433b},    // its start only
        [FNIT_PREP]    = {0x107b0d21c, 0x40,   0x1d7f77b72d502696},
        [FNIT_WALK]    = {0x107ae8a14, 0x2d7c, 0xcbd6ef0d3ddef2e9},
     },
     .start = {
        [FNIT_EMOJI]   = START(A64(0xd10303ff), A64(0x6d0523e9), A64(0xa9066ffc), A64(0xa90767fa)),   // sub sp, sp, #0xc0; stp d9, d8; stp x28, x27; stp x26, x25
        [FNIT_WHERE]   = START(A64(0xd10183ff), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // sub sp, sp, #0x60; stp x26, x25; stp x24, x23; stp x22, x21
        [FNIT_STICKER] = START(A64(0xd10243ff), A64(0x6d0223e9), A64(0xa9036ffc), A64(0xa90467fa)),   // sub sp, sp, #0x90; stp d9, d8; stp x28, x27; stp x26, x25
        [FNIT_PREP]    = START(A64(0xd10203ff), A64(0xa90557f6), A64(0xa9064ff4), A64(0xa9077bfd)),   // sub sp, sp, #0x80; stp x22, x21 / x20, x19 / x29, x30
     }},
#endif
    {0},
};
