// SPDX-License-Identifier: GPL-3.0-or-later
// ReadAllNotifications: rail.h's rows, which says what each is.

#include "../../preload/native/rail.h"

enum { RAN_NFN = RAIL_NFN };
enum { RAN_NDATA };

static const struct native_build RAN_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [RAIL_RENDER] = {0xca82a37, 0x2000, 0x930548c45a87bfb1},
        [RAIL_HEIGHT] = {0xcaa8cd8, 0x139, 0x42b1be69fdbba676},   // the whole function
        [RAIL_ITEM] = {0xca87cfe, 0x4000, 0x73936de4c64fcdac},
        [RAIL_SET] = {0x1442f4f9, 0x85, 0x1f80d88301731a25},   // the whole function
        [RAIL_STALE] = {0xca828ef, 0x148, 0x69ad2f8dd8823b3f},   // the whole function
        [RAIL_TEXT_NEW] = {0x152490c0, 0x180, 0x55590f5f35e99e17},   // the whole function
        [RAIL_TEXT_ANY] = {0x1571af90, 0x40, 0x087550e31632ce8c},
        [RAIL_STYLE] = {0x167487b0, 0xab0, 0xa264eeeee4e02ccc},   // the whole function
        [RAIL_WAIT] = {0x189ef94a, 0x40, 0x7f5fe6232d446847},
     },
     .start = {
        [RAIL_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x1000
        [RAIL_HEIGHT] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x10, 0x0f, 0x28, 0xc8),   // push r15, r14, r13, r12, rbx; sub rsp, 0x10; movaps xmm1, xmm0
        [RAIL_ITEM] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xad8
        [RAIL_WAIT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp, r15, r14, rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [RAIL_RENDER] = {0x268e7e4, 0x2000, 0xf2808fad2f4b116c},
        [RAIL_HEIGHT] = {0x2651164, 0x107, 0xb6d975fd769226f3},   // the whole function
        [RAIL_ITEM] = {0x2696e8b, 0x4000, 0xa3bbde01c223c546},
        [RAIL_SET] = {0xdae8bcc, 0x8c, 0xbbaba3590c98f9f4},   // the whole function
        [RAIL_STALE] = {0x268e6ac, 0x138, 0x394125aae655fee6},   // the whole function
        [RAIL_TEXT_NEW] = {0xb0ee790, 0x159, 0xef9df3ffb8fcd472},   // the whole function
        [RAIL_TEXT_ANY] = {0xb4b53a0, 0x40, 0x9aae3d5c6560257d},
        [RAIL_STYLE] = {0xcfefa00, 0xb69, 0xe6d2a37fdbc22747},   // the whole function
     },
     .start = {
        [RAIL_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0x28, 0x1a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; mov eax, 0x1a28
        [RAIL_HEIGHT] = START(0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x40, 0x0f, 0x29, 0x7c, 0x24, 0x30, 0x0f, 0x29, 0x74, 0x24, 0x20),   // push rsi, rdi, rbx; sub rsp, 0x40; movaps [rsp + 0x30], xmm7; movaps [rsp + 0x20], xmm6
        [RAIL_ITEM] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x0b, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xbd8
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [RAIL_RENDER] = {0x101b790dc, 0x2000, 0xef07c501f90865e6},
        [RAIL_HEIGHT] = {0x101be2c0c, 0x140, 0x0600cc9182f99597},   // the whole function
        [RAIL_ITEM] = {0x101b7cddc, 0x4000, 0xb21e5adb126f7948},
        [RAIL_SET] = {0x1094b4ce4, 0xb8, 0xeab5945ad335f2d1},   // the whole function
        [RAIL_STALE] = {0x101b78fd4, 0x108, 0x58e783d7ce48ead1},   // the whole function
        [RAIL_TEXT_NEW] = {0x109fafbf8, 0x134, 0x544e16941d994b9b},   // the whole function
        [RAIL_TEXT_ANY] = {0x10a2536a4, 0x40, 0x3788fdf466798796},
        [RAIL_STYLE] = {0x10aa3e2fc, 0xa20, 0x775777af65181cea},   // the whole function
     },
     .start = {
        [RAIL_RENDER] = START(A64(0x6db82beb), A64(0x6d0123e9), A64(0xa9026ffc), A64(0xa90367fa)),   // stp d11, d10, [sp, #-0x80]!; stp d9, d8 / x28, x27 / x26, x25
        [RAIL_HEIGHT] = START(A64(0x6dba2beb), A64(0x6d0123e9), A64(0xa9025ff8), A64(0xa90357f6)),   // stp d11, d10, [sp, #-0x60]!; stp d9, d8 / x24, x23 / x22, x21
        [RAIL_ITEM] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
     }},
#endif
    {0},
};
