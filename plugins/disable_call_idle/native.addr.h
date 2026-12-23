// SPDX-License-Identifier: GPL-3.0-or-later
// DisableCallIdle: the timers that leave a call on their own. Each is an async block whose
// Future::poll is slot 3 of its future vtable (drop, size, align, poll). Poll<()> is one byte: 0 =
// Ready.

// DCI_DM              the one function that loads "call_idle_disconnect"; vtable size 0x38
// DCI_AFK_MOVE        the one that loads "afk move" (ops-voice guild_afk_timeout.rs); size 0x38
// DCI_AFK_DISCONNECT  the one that loads "afk disconnect"; size 0x48

enum { DCI_DM, DCI_AFK_MOVE, DCI_AFK_DISCONNECT, DCI_NFN };
enum { DCI_NDATA };

static const struct native_build DCI_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [DCI_DM]             = {0x1799ca30, 0x40, 0x073afb42bdce5706},   // "call_idle_disconnect" lea at 0x1799cd72
        [DCI_AFK_MOVE]       = {0x16a2f8e4, 0x40, 0x5d81ba2ce402adba},   // "afk move" lea at 0x16a2fa58
        [DCI_AFK_DISCONNECT] = {0x16a2fd52, 0x40, 0x0ded5c52017ecffa},   // "afk disconnect" lea at 0x16a2feb4
     },
     .start = {
        [DCI_DM]             = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xe8, 0x01, 0x00, 0x00),   // push rbp..rbx; sub rsp, 0x1e8
        [DCI_AFK_MOVE]       = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xf8, 0x01, 0x00, 0x00),   // push rbp..rbx; sub rsp, 0x1f8
        [DCI_AFK_DISCONNECT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x98, 0x01, 0x00, 0x00),   // push rbp..rbx; sub rsp, 0x198
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [DCI_DM]             = {0xc4e1f70,  0x40, 0xd6cd4820d7a0dda4},   // "call_idle_disconnect" lea at 0xc4e2333
        [DCI_AFK_MOVE]       = {0x11b83cd0, 0x40, 0x4b700002c540cac0},   // "afk move" lea at 0x11b83e77
        [DCI_AFK_DISCONNECT] = {0x11b840c0, 0x40, 0xbf82c6310b8fbfe1},   // "afk disconnect" lea at 0x11b84236
     },
     .start = {
        [DCI_DM]             = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xf8, 0x01, 0x00, 0x00),   // push rbp..rbx; sub rsp, 0x1f8
        [DCI_AFK_MOVE]       = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x02, 0x00, 0x00),   // push rbp..rbx; sub rsp, 0x208
        [DCI_AFK_DISCONNECT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x98, 0x01, 0x00, 0x00),   // push rbp..rbx; sub rsp, 0x198
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [DCI_DM]             = {0x10ba5daec, 0x40, 0x8d8487ece588d51a},  // "call_idle_disconnect" ref at 0x10ba5dce8
        [DCI_AFK_MOVE]       = {0x10ae63ad8, 0x40, 0x018aa046b2d413fa},  // "afk move" ref at 0x10ae63c40
        [DCI_AFK_DISCONNECT] = {0x10ae63dc4, 0x40, 0xb04a14814f1898f4},  // "afk disconnect" ref at 0x10ae63f18
     },
     .start = {
        [DCI_DM]             = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp; stp; stp
        [DCI_AFK_MOVE]       = START(A64(0xa9bd57f6), A64(0xa9014ff4), A64(0xa9027bfd), A64(0x910083fd)),   // stp x22, x21, [sp, #-0x30]!; stp; stp x29, x30; add x29, sp, #0x20
        [DCI_AFK_DISCONNECT] = START(A64(0xd10743ff), A64(0xa9176ffc), A64(0xa91867fa), A64(0xa9195ff8)),   // sub sp, sp, #0x1d0; stp; stp; stp
     }},
#endif
    {0},
};
