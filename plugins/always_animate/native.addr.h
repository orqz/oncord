// SPDX-License-Identifier: GPL-3.0-or-later
// AlwaysAnimate: the getters of three settings, patched to return "animate" (1, for stickers 0).

// They read text_and_images in PreloadedUserSettings: the unsaved copy if there is one ([s +
// 0x1268] != -1), else the synced one ([s + 0x208]).
//   animate_emoji     byte +0x321 (unsaved +0x1381), anything but false animates
//   gif_auto_play     byte +0x31e (unsaved +0x137e), the same
//   animate_stickers  +0x2cc (unsaved +0x132c): 0 always, 1 on interaction, 2 never

// To find them: one function, the settings page, loads both "set-gif" and "set-anim-emoji". Each
// row reads its default a few calls before its action id, through a helper (settings + 0x6808) that
// calls the getter. The sticker getter is the page's callee doing the 0/1/2 mapping. Windows has no
// .pdata for these leaf functions, so their lengths run to the ret.

enum { AA_EMOJI, AA_GIFS, AA_STICKERS, AA_NFN };
enum { AA_NDATA };

static const struct native_build AA_BUILDS[] = {
#if NATIVE_LINUX
    // page 0xb0e8e0e ("set-gif" lea 0xb0e9e60, "set-anim-emoji" 0xb0ea0a0);
    // helpers 0xb001938 (gif), 0xb0018de (emoji), getters through GOT slots
    {"2.0.101989",
     .fn = {
        [AA_EMOJI]    = {0x1a4ab206, 0x47, 0x395b27669233e2be},   // the whole function
        [AA_GIFS]     = {0x1a4ab24d, 0x47, 0x6fb5c51a7a5449fb},   // the whole function
        [AA_STICKERS] = {0x1a4ab619, 0x56, 0x429e77f2924f4495},   // the whole function
     },
     .patch = {
        {0x1a4ab206, FROM(0x83, 0xbf, 0x68, 0x12), TO(0x6a, 0x01, 0x58, 0xc3)},   // cmp dword [rdi + 0x1268], -1 -> push 1; pop rax; ret
        {0x1a4ab24d, FROM(0x83, 0xbf, 0x68, 0x12), TO(0x6a, 0x01, 0x58, 0xc3)},
        {0x1a4ab619, FROM(0x83, 0xbf, 0x68, 0x12), TO(0x6a, 0x00, 0x58, 0xc3)},   // -> push 0; pop rax; ret
     }},
#elif NATIVE_WINDOWS
    // page 0x2846af ("set-gif" lea 0x285dfa, "set-anim-emoji" 0x28608f);
    // gif helper 0x211860 calls 0xfd62b8d
    {"2.0.101989",
     .fn = {
        [AA_EMOJI]    = {0xfd62b46, 0x47, 0x86b0a8a83ce1c433},    // to its ret
        [AA_GIFS]     = {0xfd62b8d, 0x47, 0xa359fc27f27fafd2},    // to its ret
        [AA_STICKERS] = {0xfd62fde, 0x58, 0x366a063f392f2f27},    // to its ret
     },
     .patch = {
        {0xfd62b46, FROM(0x83, 0xb9, 0x68, 0x12), TO(0x6a, 0x01, 0x58, 0xc3)},    // cmp dword [rcx + 0x1268], -1 -> push 1; pop rax; ret
        {0xfd62b8d, FROM(0x83, 0xb9, 0x68, 0x12), TO(0x6a, 0x01, 0x58, 0xc3)},
        {0xfd62fde, FROM(0x83, 0xb9, 0x68, 0x12), TO(0x6a, 0x00, 0x58, 0xc3)},    // -> push 0; pop rax; ret
     }},
#elif NATIVE_MAC
    // page 0x10027ac2c ("set-gif" ref 0x10027b804, "set-anim-emoji"
    // 0x10027ba68); helpers 0x100225104 (gif), 0x100225098 (emoji) call
    // the getters through branch islands 0x107c26284 / 0x107c26280
    {"2.0.101989",
     .fn = {
        [AA_EMOJI]    = {0x10e498190, 0x54, 0x30831095e46a8dac},  // the whole function
        [AA_GIFS]     = {0x10e4981e4, 0x54, 0x6aa141e2038d97d1},  // the whole function
        [AA_STICKERS] = {0x10e498594, 0x5c, 0xa49d37410a8a1a29},  // the whole function
     },
     .patch = {
        {0x10e498190, FROM(A64(0xf9493408), A64(0xb100051f)), TO(A64(0x52800020), A64(0xd65f03c0))},   // ldr x8, [x0, #0x1268]; cmn -> mov w0, #1; ret
        {0x10e4981e4, FROM(A64(0xf9493408), A64(0xb100051f)), TO(A64(0x52800020), A64(0xd65f03c0))},
        {0x10e498594, FROM(A64(0xf9493408), A64(0xb9532809)), TO(A64(0x52800000), A64(0xd65f03c0))},   // -> mov w0, #0; ret
     }},
#endif
    {0},
};
