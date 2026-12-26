// SPDX-License-Identifier: GPL-3.0-or-later
// VoiceChatDoubleClick: where a click in the server's channel list asks Phoenix to open a channel.

// VDC_NAVIGATE  navigate(nav, channel id, join, x, cx), the one function with nav_core.rs line
//               129's Location. With `join` set it asks the channel's kind (0xd = stage, 0xfffe =
//               not a call), hands a voice or stage channel to the voice crate's join hook and
//               returns. With it clear it opens the channel like any other, as the quick switcher
//               does. Checked whole for what the flag means.
// VDC_SIDEBAR   the channel list's wrapper, (nav, channel id, a byte, x, cx): stores the byte at
//               nav+0x92e, calls navigate with join = 1, then stores 2 there. The one short
//               function that writes nav+0x92e twice around a navigate call.

enum { VDC_SIDEBAR, VDC_NAVIGATE, VDC_NFN };
enum { VDC_NDATA };

#define VDC_SOURCE 0x92e       // nav: the click's source byte, 2 when idle

static const struct native_build VDC_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [VDC_SIDEBAR]  = {0x11d72fa1, 0x1e, 0x40d55949bc49d07e},    // the whole function
        [VDC_NAVIGATE] = {0x11d72413, 0x3bb, 0x29497268ddbf3862},   // the whole function
     },
     .start = {
        [VDC_SIDEBAR] = START(0x53, 0x48, 0x89, 0xfb, 0x88, 0x97, 0x2e, 0x09, 0x00, 0x00, 0xba, 0x01, 0x00, 0x00, 0x00),   // push rbx; mov rbx, rdi; mov [rdi+0x92e], dl; mov edx, 1
     }},
    {"2.0.102170",
     .fn = {
        [VDC_SIDEBAR]  = {0x11d732e1, 0x1e, 0xa1a1fb87b7176224},    // the whole function
        [VDC_NAVIGATE] = {0x11d72753, 0x3bb, 0x49dbb45a1fc8b278},   // the whole function
     },
     .start = {
        [VDC_SIDEBAR] = START(0x53, 0x48, 0x89, 0xfb, 0x88, 0x97, 0x2e, 0x09, 0x00, 0x00, 0xba, 0x01, 0x00, 0x00, 0x00),   // push rbx; mov rbx, rdi; mov [rdi+0x92e], dl; mov edx, 1
     }},
    {"2.0.102204",
     .fn = {
        [VDC_SIDEBAR]  = {0x11d79621, 0x1e, 0x2483f83836bf8040},    // the whole function
        [VDC_NAVIGATE] = {0x11d78a93, 0x3bb, 0x09e0b54aeb730c4c},   // the whole function
     },
     .start = {
        [VDC_SIDEBAR] = START(0x53, 0x48, 0x89, 0xfb, 0x88, 0x97, 0x2e, 0x09, 0x00, 0x00, 0xba, 0x01, 0x00, 0x00, 0x00),   // push rbx; mov rbx, rdi; mov [rdi+0x92e], dl; mov edx, 1
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [VDC_SIDEBAR]  = {0x8a0036e, 0x2e, 0x8cf25ebf82e752f2},     // the whole function
        [VDC_NAVIGATE] = {0x89ff5c9, 0x3a0, 0xfb1960eaabe33d02},    // the whole function
     },
     .start = {
        [VDC_SIDEBAR] = START(0x56, 0x48, 0x83, 0xec, 0x30, 0x48, 0x89, 0xce, 0x48, 0x8b, 0x44, 0x24, 0x60, 0x44, 0x88, 0x81, 0x2e, 0x09, 0x00, 0x00),   // push rsi; sub rsp, 0x30; mov rsi, rcx; mov rax, [rsp+0x60]; mov [rcx+0x92e], r8b
     }},
    {"2.0.102170",
     .fn = {
        [VDC_SIDEBAR]  = {0x8a0036e, 0x2e, 0x8cf25ebf82e752f2},     // the whole function
        [VDC_NAVIGATE] = {0x89ff5c9, 0x3a0, 0xfbd7ba046db55731},    // the whole function
     },
     .start = {
        [VDC_SIDEBAR] = START(0x56, 0x48, 0x83, 0xec, 0x30, 0x48, 0x89, 0xce, 0x48, 0x8b, 0x44, 0x24, 0x60, 0x44, 0x88, 0x81, 0x2e, 0x09, 0x00, 0x00),   // push rsi; sub rsp, 0x30; mov rsi, rcx; mov rax, [rsp+0x60]; mov [rcx+0x92e], r8b
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [VDC_SIDEBAR]  = {0x106fba8dc, 0x30, 0x4988dd237b7d570f},   // the whole function
        [VDC_NAVIGATE] = {0x106fb9d48, 0x334, 0x66842dfd937ccf41},  // the whole function
     },
     .start = {
        [VDC_SIDEBAR] = START(A64(0xa9be4ff4), A64(0xa9017bfd), A64(0x910043fd), A64(0xaa0003f3)),   // stp x20, x19, [sp, #-0x20]!; stp x29, x30, [sp, #0x10]; add x29, sp, #0x10; mov x19, x0
     }},
    {"2.0.102170",
     .fn = {
        [VDC_SIDEBAR]  = {0x106fba8dc, 0x30, 0x4988dd237b7d570f},   // the whole function
        [VDC_NAVIGATE] = {0x106fb9d48, 0x334, 0xcb9a22a22a983448},  // the whole function
     },
     .start = {
        [VDC_SIDEBAR] = START(A64(0xa9be4ff4), A64(0xa9017bfd), A64(0x910043fd), A64(0xaa0003f3)),   // stp x20, x19, [sp, #-0x20]!; stp x29, x30, [sp, #0x10]; add x29, sp, #0x10; mov x19, x0
     }},
#endif
    {0},
};
