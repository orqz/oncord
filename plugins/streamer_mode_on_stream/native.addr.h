// SPDX-License-Identifier: GPL-3.0-or-later
// StreamerModeOnStream: Phoenix's own switch for Streamer Mode, for the account that is signed in.

#include "../../preload/native/chat_pane.h"
#include "../../preload/native/redraw.h"

// SMS_SET  (u8 on, u8 by itself, &mut App): what Phoenix calls when OBS starts, and for its shortcut. It has two
//          callers: that shortcut's action, which gives it the opposite of SMS_GET, and the function that looks through
//          the running programs. Found from the settings page: the switch "set-streamer" calls the same for one account.
// SMS_GET  (&App) -> u8: is it on?
// The rest: chat_pane.h's rows for the window's events, and redraw.h's tick
enum {
    SMS_SET = CP_DROP + 1,
    SMS_GET,
    SMS_NFN,
    SMS_WAIT = SMS_NFN   // Linux only
};
enum { SMS_NDATA };

static const struct native_build SMS_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.102170",
     .fn = {
        [CP_DISPATCH] = {0x166d6220, 0x40, 0x66af24e7f5dda34f},
        [CP_DROP]     = {0x16529810, 0x40, 0x82e607918c4c8454},
        [SMS_SET] = {0x134b5359, 0x24, 0x705ab4c075e5e314},
        [SMS_GET] = {0x134b5f0b, 0x16, 0xca4f62daccdda1fd},
        [SMS_WAIT]     = {0x189efe6a, 0x40, 0x8606e28c191b5e47},
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x08, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x8c8
        [SMS_WAIT]     = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp; push r15; push r14; push rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
     }},
    {"2.0.102204",
     .fn = {
        [CP_DISPATCH] = {0x166df860, 0x40, 0x66af24e7f5dda34f},
        [CP_DROP]     = {0x16532e50, 0x40, 0x026628bcee7cba8c},
        [SMS_SET] = {0x134bb699, 0x40, 0xbf9163a9872c8ac5},
        [SMS_GET] = {0x134bc24b, 0x40, 0x5303991268253e76},
        [SMS_WAIT]     = {0x189f94aa, 0x40, 0xad12dfb8e3576917},
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x08, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x8c8
        [SMS_WAIT]     = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp; push r15; push r14; push rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
     }},
#elif NATIVE_WINDOWS
    {"2.0.102170",
     .fn = {
        [CP_DISPATCH] = {0xb95c030, 0x40, 0xb20b03219152aa55},
        [CP_DROP]     = {0xb858cd0, 0x40, 0x3ec17e37440949d7},
        [SMS_SET] = {0x9edb793, 0x40, 0x64ea38ac01a5feac},
        [SMS_GET] = {0x9edc53c, 0x40, 0x08cd5b83853ac943},
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x38, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xa38
     }},
#elif NATIVE_MAC
    {"2.0.102170",
     .fn = {
        [CP_DISPATCH] = {0x10aa02080, 0x40, 0xc1b8bafd3d06b859},
        [CP_DROP]     = {0x10a961680, 0x40, 0x925f7891ef0e5f5f},
        [SMS_SET] = {0x1084d9294, 0x40, 0x91af3a10fb7c1520},
        [SMS_GET] = {0x1084d9d98, 0x40, 0xeb8b9e74284899af},
     },
     .start = {
        [CP_DISPATCH] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
     }},
#endif
    {0},
};
