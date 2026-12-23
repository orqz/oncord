// SPDX-License-Identifier: GPL-3.0-or-later
// MutedServersActivityBadge: where Phoenix leaves a muted server's activity out.

// MSAB_SUMMARY builds the media indicator of a server icon and returns an empty one early for a
// muted server. The patch is the branch right after its mute check, made never to be taken.

// To find it: the server tooltip, the one function loading
// "GUILD_JOIN_REQUEST_STATUS_TOOLTIP_STARTED", has a small callee "is muted" that gets the guild's
// settings (add 0xc0b8 to the store, kind 1). Of that check's ten callers, the summary is the one
// that also compares a channel's type (u16 at +0xbc) with 13, a stage.

enum { MSAB_SUMMARY, MSAB_NFN };
enum { MSAB_NDATA };

static const struct native_build MSAB_BUILDS[] = {
#if NATIVE_LINUX
    // tooltip 0xca74ba4; check 0x1a0f86d0 (called through GOT slot
    // 0x1b5c22a8); summary calls it at 0x16482ab1
    {"2.0.101989",
     .fn = {
        [MSAB_SUMMARY] = {0x1648290b, 0xdff, 0xa7b6744fb9b5ee0d},   // the whole function
     },
     .patch = {
        {0x16482ae1, FROM(0x84, 0xc0), TO(0x30, 0xc0)},   // test al, al -> xor al, al: the jne to the empty answer never jumps
     }},
    {"2.0.102170",
     .fn = {
        [MSAB_SUMMARY] = {0x16482c4b, 0xdff, 0xf2c9e8ade8719fe4},   // the whole function
     },
     .patch = {
        {0x16482e21, FROM(0x84, 0xc0), TO(0x30, 0xc0)},   // test al, al -> xor al, al: the jne to the empty answer never jumps
     }},
#elif NATIVE_WINDOWS
    // tooltip 0x263c4a0; check 0xcd9a350; summary calls it at 0xeb296d5
    {"2.0.101989",
     .fn = {
        [MSAB_SUMMARY] = {0xeb2951d, 0xc89, 0x854c8edea415bea0},    // the whole function
     },
     .patch = {
        {0xeb29709, FROM(0x84, 0xc0), TO(0x30, 0xc0)},    // test al, al -> xor al, al
     }},
    {"2.0.102170",
     .fn = {
        [MSAB_SUMMARY] = {0xeb4a16d, 0xc89, 0x76530145e417d45e},    // the whole function
     },
     .patch = {
        {0xeb4a359, FROM(0x84, 0xc0), TO(0x30, 0xc0)},    // test al, al -> xor al, al
     }},
#elif NATIVE_MAC
    // tooltip 0x101bd124c; check 0x10e1fd718 (also reached through the branch
    // island 0x107c24098); summary calls it at 0x10a913708
    {"2.0.101989",
     .fn = {
        [MSAB_SUMMARY] = {0x10a9135ac, 0x95c, 0xf5b8f0d99eedeba7},  // the whole function
     },
     .patch = {
        {0x10a913710, FROM(A64(0x360000e0)), TO(A64(0x14000007))},   // tbz w0, #0, 0x10a91372c -> b 0x10a91372c: always "not muted"
     }},
    {"2.0.102170",
     .fn = {
        [MSAB_SUMMARY] = {0x10a9135ac, 0x95c, 0x0ecf77d54a71ae56},  // the whole function
     },
     .patch = {
        {0x10a913710, FROM(A64(0x360000e0)), TO(A64(0x14000007))},
     }},
#endif
    {0},
};
