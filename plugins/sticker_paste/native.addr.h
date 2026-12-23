// SPDX-License-Identifier: GPL-3.0-or-later
// StickerPaste: where Phoenix decides if a picked sticker waits or is sent at once.

// SP_CHAT  waits(store, channel, place, text, len) -> bool, for the chat
// SP_POST  waits(store, channel, kind, place, text, len) -> bool, the same for a composer with drafts of its own
// To find them: both end in a call to one small function (place, text, len, any files, a sticker waits already): yes
// with a file or a sticker, for place 1 with two words or more, for place 0 with any text, else no. Nothing else calls
// it. The composer draws the waiting sticker beside "chat-sticker-preview", from the same store. On all three
// systems that function has the same steps: 0x182cc3c3 Linux, 0xe87ed96 Windows, 0x10c6d8290 macOS.

enum { SP_CHAT, SP_POST, SP_NFN };
enum { SP_NDATA };

static const struct native_build SP_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [SP_CHAT] = {0x10ca996e, 0x40, 0x52e0010ac9f3f59c},
        [SP_POST] = {0xcf82258, 0x40, 0x945051d119ed13f1},
     },
     .start = {
        [SP_CHAT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x28),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x28
        [SP_POST] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x28),   // the same
     }},
    {"2.0.102170",
     .fn = {
        [SP_CHAT] = {0x10ca9cae, 0x40, 0x41d2eebc2fadd451},
        [SP_POST] = {0xcf82598, 0x40, 0xc44711725fa0509f},
     },
     .start = {
        [SP_CHAT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x28),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x28
        [SP_POST] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x28),   // the same
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [SP_CHAT] = {0x79b2ccc, 0x40, 0xbfaf96823bde0235},
        [SP_POST] = {0x2cd7295, 0x40, 0x59a12d8581305bac},
     },
     .start = {
        [SP_CHAT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x68, 0x48, 0x8d, 0x6c, 0x24, 0x60),   // push rbp, r15, r14, rsi, rdi, rbx; sub rsp, 0x68; lea rbp, [rsp + 0x60]
        [SP_POST] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x68, 0x48, 0x8d, 0x6c, 0x24, 0x60),   // the same
     }},
    {"2.0.102170",
     .fn = {
        [SP_CHAT] = {0x79b2ccc, 0x40, 0xa23795ac13bf9f74},
        [SP_POST] = {0x2cd7295, 0x40, 0x7f86b546a3d50696},
     },
     .start = {
        [SP_CHAT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x68, 0x48, 0x8d, 0x6c, 0x24, 0x60),   // push rbp, r15, r14, rsi, rdi, rbx; sub rsp, 0x68; lea rbp, [rsp + 0x60]
        [SP_POST] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x68, 0x48, 0x8d, 0x6c, 0x24, 0x60),   // the same
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [SP_CHAT] = {0x1060a4c7c, 0x40, 0x0ae69831aec0e602},
        [SP_POST] = {0x102147958, 0x40, 0x1a0c7849186ec651},
     },
     .start = {
        [SP_CHAT] = START(A64(0xd101c3ff), A64(0xa9035ff8), A64(0xa90457f6), A64(0xa9054ff4)),   // sub sp, sp, #0x70; stp x24, x23 / x22, x21 / x20, x19
        [SP_POST] = START(A64(0xd101c3ff), A64(0xa9035ff8), A64(0xa90457f6), A64(0xa9054ff4)),   // the same
     }},
    {"2.0.102170",
     .fn = {
        [SP_CHAT] = {0x1060a4c7c, 0x40, 0x71c491a527e3c32d},
        [SP_POST] = {0x102147958, 0x40, 0x1a0c7849186ec651},
     },
     .start = {
        [SP_CHAT] = START(A64(0xd101c3ff), A64(0xa9035ff8), A64(0xa90457f6), A64(0xa9054ff4)),   // sub sp, sp, #0x70; stp x24, x23 / x22, x21 / x20, x19
        [SP_POST] = START(A64(0xd101c3ff), A64(0xa9035ff8), A64(0xa90457f6), A64(0xa9054ff4)),   // the same
     }},
#endif
    {0},
};
