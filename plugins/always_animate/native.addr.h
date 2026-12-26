// SPDX-License-Identifier: GPL-3.0-or-later
// AlwaysAnimate: the getters of three settings, patched to return "animate" (1, for stickers 0),
// and where avatars, server icons and server banners wait for the mouse.

// They read text_and_images in PreloadedUserSettings: the unsaved copy if there is one ([s +
// 0x1268] != -1), else the synced one ([s + 0x208]).
//   animate_emoji     byte +0x321 (unsaved +0x1381), anything but false animates
//   gif_auto_play     byte +0x31e (unsaved +0x137e), the same
//   animate_stickers  +0x2cc (unsaved +0x132c): 0 always, 1 on interaction, 2 never

// To find them: one function, the settings page, loads both "set-gif" and "set-anim-emoji". Each
// row reads its default a few calls before its action id, through a helper (settings + 0x6808) that
// calls the getter. The sticker getter is the page's callee doing the 0/1/2 mapping. Windows has no
// .pdata for these leaf functions, so their lengths run to the ret.

// AA_AVATAR(motion, inside, timed): may an avatar (or its decoration or nameplate) move now?
//   = kind 3 of the shared rule, with "inside" only if motion +0xf (keep still) is 0
// AA_RAIL: a server in the server list. "guild" + id is hovered -> the rule for kind 5 -> the
//   moving address of the icon, else the still one
// AA_CLOCK(clock, motion, moves, shown, now in ms): the server banner's 5 seconds after opening
//   a server; clock {1 = plays, until, u8 +0x10: was shown, u8 +0x11}

// To find them: AA_RAIL is the only function to use (on Windows and macOS: to call the one that
// uses) "rail-invites-paused". It passes 5 and 1 to a two-instruction wrapper of the shared rule.
// AA_AVATAR lies just before that rule, passes 3 and has nine callers. AA_CLOCK is the only caller
// of the rule's settings helper (the function after the wrapper) with 0x1388 in it.

enum { AA_EMOJI, AA_GIFS, AA_STICKERS, AA_CLOCK, AA_RAIL, AA_AVATAR, AA_NFN };
enum { AA_NDATA };
#define AA_ICONS 3     // the patch for server icons, after those of the getters
#define AA_AVATARS 4   // the one for avatars

static const struct native_build AA_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [AA_EMOJI]    = {0x1a4ab206, 0x47, 0x395b27669233e2be},   // the whole function
        [AA_GIFS]     = {0x1a4ab24d, 0x47, 0x6fb5c51a7a5449fb},   // the whole function
        [AA_STICKERS] = {0x1a4ab619, 0x56, 0x429e77f2924f4495},   // the whole function
        [AA_CLOCK]    = {0x190be34f, 0x77, 0x06bb162ebb38927b},   // the whole function
        [AA_RAIL]     = {0xca9f0e4, 0x3cb8, 0x280299493ee70a46},   // the whole function
        [AA_AVATAR]   = {0x190b7158, 0x22, 0x76aab778af633fc2},   // the whole function
     },
     .start = {
        [AA_CLOCK] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x18, 0x89, 0xcb, 0x49, 0x89, 0xfe),
     },
     .patch = {
        {0x1a4ab206, FROM(0x83, 0xbf, 0x68, 0x12), TO(0x6a, 0x01, 0x58, 0xc3)},   // cmp dword [rdi + 0x1268], -1 -> push 1; pop rax; ret
        {0x1a4ab24d, FROM(0x83, 0xbf, 0x68, 0x12), TO(0x6a, 0x01, 0x58, 0xc3)},
        {0x1a4ab619, FROM(0x83, 0xbf, 0x68, 0x12), TO(0x6a, 0x00, 0x58, 0xc3)},   // -> push 0; pop rax; ret
        // je (the mouse isn't on it) -> a 6-byte nop
        {0xca9f309, FROM(0x0f, 0x84, 0xca, 0x00, 0x00, 0x00), TO(0x66, 0x0f, 0x1f, 0x44, 0x00, 0x00)},
        // and al, sil (the mouse is on it) -> a 3-byte nop
        {0x190b7163, FROM(0x40, 0x20, 0xf0), TO(0x0f, 0x1f, 0x00)},
     }},
    {"2.0.102170",
     .fn = {
        [AA_EMOJI]    = {0x1a4ab706, 0x47, 0x395b27669233e2be},   // the whole function
        [AA_GIFS]     = {0x1a4ab74d, 0x47, 0x6fb5c51a7a5449fb},   // the whole function
        [AA_STICKERS] = {0x1a4abb19, 0x56, 0x429e77f2924f4495},   // the whole function
        [AA_CLOCK]    = {0x190be86f, 0x77, 0xc23be0d4051952a0},   // the whole function
        [AA_RAIL]     = {0xca9f424, 0x3cb8, 0x051aa97da50536ac},   // the whole function
        [AA_AVATAR]   = {0x190b7678, 0x22, 0x1c34f57d2c505822},   // the whole function
     },
     .start = {
        [AA_CLOCK] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x18, 0x89, 0xcb, 0x49, 0x89, 0xfe),
     },
     .patch = {
        {0x1a4ab706, FROM(0x83, 0xbf, 0x68, 0x12), TO(0x6a, 0x01, 0x58, 0xc3)},   // cmp dword [rdi + 0x1268], -1 -> push 1; pop rax; ret
        {0x1a4ab74d, FROM(0x83, 0xbf, 0x68, 0x12), TO(0x6a, 0x01, 0x58, 0xc3)},
        {0x1a4abb19, FROM(0x83, 0xbf, 0x68, 0x12), TO(0x6a, 0x00, 0x58, 0xc3)},   // -> push 0; pop rax; ret
        // je (the mouse isn't on it) -> a 6-byte nop
        {0xca9f649, FROM(0x0f, 0x84, 0xca, 0x00, 0x00, 0x00), TO(0x66, 0x0f, 0x1f, 0x44, 0x00, 0x00)},
        // and al, sil (the mouse is on it) -> a 3-byte nop
        {0x190b7683, FROM(0x40, 0x20, 0xf0), TO(0x0f, 0x1f, 0x00)},
     }},
    {"2.0.102204",
     .fn = {
        [AA_EMOJI]    = {0x1a4b44d6, 0x47, 0x395b27669233e2be},   // the whole function
        [AA_GIFS]     = {0x1a4b451d, 0x47, 0x6fb5c51a7a5449fb},   // the whole function
        [AA_STICKERS] = {0x1a4b48e9, 0x56, 0x429e77f2924f4495},   // the whole function
        [AA_CLOCK]    = {0x190c7daf, 0x77, 0x50218181d7c735f6},   // the whole function
        [AA_RAIL]     = {0xcaa13e4, 0x3cb8, 0xdc228b16564cbdf7},   // the whole function
        [AA_AVATAR]   = {0x190c0bb8, 0x22, 0xfe552dc494567b89},   // the whole function
     },
     .start = {
        [AA_CLOCK] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x18, 0x89, 0xcb, 0x49, 0x89, 0xfe),
     },
     .patch = {
        {0x1a4b44d6, FROM(0x83, 0xbf, 0x68, 0x12), TO(0x6a, 0x01, 0x58, 0xc3)},   // cmp dword [rdi + 0x1268], -1 -> push 1; pop rax; ret
        {0x1a4b451d, FROM(0x83, 0xbf, 0x68, 0x12), TO(0x6a, 0x01, 0x58, 0xc3)},
        {0x1a4b48e9, FROM(0x83, 0xbf, 0x68, 0x12), TO(0x6a, 0x00, 0x58, 0xc3)},   // -> push 0; pop rax; ret
        // je (the mouse isn't on it) -> a 6-byte nop
        {0xcaa1609, FROM(0x0f, 0x84, 0xca, 0x00, 0x00, 0x00), TO(0x66, 0x0f, 0x1f, 0x44, 0x00, 0x00)},
        // and al, sil (the mouse is on it) -> a 3-byte nop
        {0x190c0bc3, FROM(0x40, 0x20, 0xf0), TO(0x0f, 0x1f, 0x00)},
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [AA_EMOJI]    = {0xfd62b46, 0x47, 0x86b0a8a83ce1c433},    // to its ret
        [AA_GIFS]     = {0xfd62b8d, 0x47, 0xa359fc27f27fafd2},    // to its ret
        [AA_STICKERS] = {0xfd62fde, 0x58, 0x366a063f392f2f27},    // to its ret
        [AA_CLOCK]    = {0xe3e964e, 0x72, 0xd0569d41d3a95d6b},    // the whole function
        [AA_RAIL]     = {0x26b0a9e, 0x2cb3, 0x5483044b174d7844},  // the whole function
        [AA_AVATAR]   = {0xe3e47c7, 0x1b, 0x6438f48467ffb5cb},    // to its ret
     },
     .start = {
        // push rsi; push rdi; push rbx; sub rsp, 0x40; mov ebx, r9d; mov rsi, rcx; test r9b, r9b
        [AA_CLOCK] = START(0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x40, 0x44, 0x89, 0xcb, 0x48, 0x89, 0xce, 0x45, 0x84, 0xc9),
     },
     .patch = {
        {0xfd62b46, FROM(0x83, 0xb9, 0x68, 0x12), TO(0x6a, 0x01, 0x58, 0xc3)},    // cmp dword [rcx + 0x1268], -1 -> push 1; pop rax; ret
        {0xfd62b8d, FROM(0x83, 0xb9, 0x68, 0x12), TO(0x6a, 0x01, 0x58, 0xc3)},
        {0xfd62fde, FROM(0x83, 0xb9, 0x68, 0x12), TO(0x6a, 0x00, 0x58, 0xc3)},    // -> push 0; pop rax; ret
        // je (the mouse isn't on it) -> a 6-byte nop
        {0x26b0d00, FROM(0x0f, 0x84, 0xd2, 0x00, 0x00, 0x00), TO(0x66, 0x0f, 0x1f, 0x44, 0x00, 0x00)},
        // and r9b, al (r9b: the mouse is on it) -> mov r9b, al
        {0xe3e47d5, FROM(0x41, 0x20, 0xc1), TO(0x41, 0x88, 0xc1)},
     }},
    {"2.0.102170",
     .fn = {
        [AA_EMOJI]    = {0xfd69dd6, 0x47, 0x86b0a8a83ce1c433},    // to its ret
        [AA_GIFS]     = {0xfd69e1d, 0x47, 0xa359fc27f27fafd2},    // to its ret
        [AA_STICKERS] = {0xfd6a26e, 0x58, 0x366a063f392f2f27},    // to its ret
        [AA_CLOCK]    = {0xe40a36e, 0x72, 0xd0569d41d3a95d6b},    // the whole function
        [AA_RAIL]     = {0x26b0a9e, 0x2cb3, 0xba69d64565c72857},  // the whole function
        [AA_AVATAR]   = {0xe4054e7, 0x1b, 0x6438f48467ffb5cb},    // to its ret
     },
     .start = {
        // push rsi; push rdi; push rbx; sub rsp, 0x40; mov ebx, r9d; mov rsi, rcx; test r9b, r9b
        [AA_CLOCK] = START(0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x40, 0x44, 0x89, 0xcb, 0x48, 0x89, 0xce, 0x45, 0x84, 0xc9),
     },
     .patch = {
        {0xfd69dd6, FROM(0x83, 0xb9, 0x68, 0x12), TO(0x6a, 0x01, 0x58, 0xc3)},    // cmp dword [rcx + 0x1268], -1 -> push 1; pop rax; ret
        {0xfd69e1d, FROM(0x83, 0xb9, 0x68, 0x12), TO(0x6a, 0x01, 0x58, 0xc3)},
        {0xfd6a26e, FROM(0x83, 0xb9, 0x68, 0x12), TO(0x6a, 0x00, 0x58, 0xc3)},    // -> push 0; pop rax; ret
        // je (the mouse isn't on it) -> a 6-byte nop
        {0x26b0d00, FROM(0x0f, 0x84, 0xd2, 0x00, 0x00, 0x00), TO(0x66, 0x0f, 0x1f, 0x44, 0x00, 0x00)},
        // and r9b, al (r9b: the mouse is on it) -> mov r9b, al
        {0xe4054f5, FROM(0x41, 0x20, 0xc1), TO(0x41, 0x88, 0xc1)},
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [AA_EMOJI]    = {0x10e498190, 0x54, 0x30831095e46a8dac},  // the whole function
        [AA_GIFS]     = {0x10e4981e4, 0x54, 0x6aa141e2038d97d1},  // the whole function
        [AA_STICKERS] = {0x10e498594, 0x5c, 0xa49d37410a8a1a29},  // the whole function
        [AA_CLOCK]    = {0x10d225688, 0x84, 0x485cd11606ddd111},  // the whole function
        [AA_RAIL]     = {0x101b8a728, 0x2860, 0x98e62c229dcccabc},   // the whole function
        [AA_AVATAR]   = {0x10d2225a0, 0x24, 0x689b3d3e16170e91},  // the whole function
     },
     .start = {
        // sub sp, sp, #0x50; stp x22, x21, [sp, #0x20]; stp x20, x19, [sp, #0x30]; stp x29, x30, [sp, #0x40]
        [AA_CLOCK] = START(A64(0xd10143ff), A64(0xa90257f6), A64(0xa9034ff4), A64(0xa9047bfd)),
     },
     .patch = {
        {0x10e498190, FROM(A64(0xf9493408), A64(0xb100051f)), TO(A64(0x52800020), A64(0xd65f03c0))},   // ldr x8, [x0, #0x1268]; cmn -> mov w0, #1; ret
        {0x10e4981e4, FROM(A64(0xf9493408), A64(0xb100051f)), TO(A64(0x52800020), A64(0xd65f03c0))},
        {0x10e498594, FROM(A64(0xf9493408), A64(0xb9532809)), TO(A64(0x52800000), A64(0xd65f03c0))},   // -> mov w0, #0; ret
        {0x101b8a914, FROM(A64(0x36000428)), TO(A64(0xd503201f))},   // tbz w8, #0 (the mouse isn't on it) -> nop
        {0x10d2225b0, FROM(A64(0x0a080023)), TO(A64(0x2a0803e3))},   // and w3, w1, w8 (w1: the mouse is on it) -> mov w3, w8
     }},
    {"2.0.102170",
     .fn = {
        [AA_EMOJI]    = {0x10e498bd0, 0x54, 0x30831095e46a8dac},  // the whole function
        [AA_GIFS]     = {0x10e498c24, 0x54, 0x6aa141e2038d97d1},  // the whole function
        [AA_STICKERS] = {0x10e498fd4, 0x5c, 0xa49d37410a8a1a29},  // the whole function
        [AA_CLOCK]    = {0x10d2260c8, 0x84, 0x485cd11606ddd111},  // the whole function
        [AA_RAIL]     = {0x101b8a728, 0x2860, 0x34bb0dde19f03b55},   // the whole function
        [AA_AVATAR]   = {0x10d222fe0, 0x24, 0x689b3d3e16170e91},  // the whole function
     },
     .start = {
        // sub sp, sp, #0x50; stp x22, x21, [sp, #0x20]; stp x20, x19, [sp, #0x30]; stp x29, x30, [sp, #0x40]
        [AA_CLOCK] = START(A64(0xd10143ff), A64(0xa90257f6), A64(0xa9034ff4), A64(0xa9047bfd)),
     },
     .patch = {
        {0x10e498bd0, FROM(A64(0xf9493408), A64(0xb100051f)), TO(A64(0x52800020), A64(0xd65f03c0))},   // ldr x8, [x0, #0x1268]; cmn -> mov w0, #1; ret
        {0x10e498c24, FROM(A64(0xf9493408), A64(0xb100051f)), TO(A64(0x52800020), A64(0xd65f03c0))},
        {0x10e498fd4, FROM(A64(0xf9493408), A64(0xb9532809)), TO(A64(0x52800000), A64(0xd65f03c0))},   // -> mov w0, #0; ret
        {0x101b8a914, FROM(A64(0x36000428)), TO(A64(0xd503201f))},   // tbz w8, #0 (the mouse isn't on it) -> nop
        {0x10d222ff0, FROM(A64(0x0a080023)), TO(A64(0x2a0803e3))},   // and w3, w1, w8 (w1: the mouse is on it) -> mov w3, w8
     }},
#endif
    {0},
};
