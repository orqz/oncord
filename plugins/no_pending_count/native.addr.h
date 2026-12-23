// SPDX-License-Identifier: GPL-3.0-or-later
// NoPendingCount: where Phoenix counts incoming friend requests for its badges.

// The relationship store keeps a tally by type (incoming requests are word 1) and a count of game
// friend requests. Each patch makes their sum 0. x86-64: the load of the tally word becomes `xor
// reg, reg` and a nop; arm64: the clamp of the sum becomes `mov reg, xzr`.
//   NP_DM_ROW      u32 f(&store): the DM list's Friends row, the one caller near "dm-friends-link"
//   NP_HOME_BADGE  (state, count) f(&store, _): the Home button's badge, plus message requests
//                  (left)
//   NP_HOME_COUNT  u32 f(&store): the Home button's count, same sum
//   NP_TITLE       the title bar's Friends button ("title-bar:friends"): its dot is "tally word 1
//                  != 0"
//   NP_APP_BADGE   the app icon's badge (platform badge.rs): stores both side by side (+0x30,
//                  +0x34)

enum { NP_DM_ROW, NP_HOME_BADGE, NP_HOME_COUNT, NP_TITLE, NP_APP_BADGE, NP_NFN };
enum { NP_NDATA };

static const struct native_build NP_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [NP_DM_ROW]     = {0x19ecfa90, 0x50, 0xc362ec3b20deb8b5},    // the whole function
        [NP_HOME_BADGE] = {0x1a04d3b0, 0x130, 0x590a9e13c9ede823},   // the whole function
        [NP_HOME_COUNT] = {0x1a051610, 0x60, 0xc3607ff7544dffbe},    // the whole function
        [NP_TITLE]      = {0xfef34d7, 0x473, 0xed17ebdc2c2408ee},    // the whole function
        [NP_APP_BADGE]  = {0x1a052be0, 0x490, 0x193747a6fbc62d0b},   // the whole function
     },
     .patch = {
        // mov rax, [rsp+8]; add rax, [rsp+0x48] -> xor eax, eax; nop
        {0x19ecfab5, FROM(0x48, 0x8b, 0x44, 0x24, 0x08, 0x48, 0x03, 0x44, 0x24, 0x48),
                     TO(0x31, 0xc0, 0x0f, 0x1f, 0x84, 0x00, 0x00, 0x00, 0x00, 0x00)},
        // mov r15, [rsp+0x10]; add r15, [rsp+0x50] -> xor r15d, r15d; nop
        {0x1a04d3e3, FROM(0x4c, 0x8b, 0x7c, 0x24, 0x10, 0x4c, 0x03, 0x7c, 0x24, 0x50),
                     TO(0x45, 0x31, 0xff, 0x0f, 0x1f, 0x80, 0x00, 0x00, 0x00, 0x00)},
        // mov r14, [rsp+0x10]; add r14, [rsp+0x50] -> xor r14d, r14d; nop
        {0x1a051639, FROM(0x4c, 0x8b, 0x74, 0x24, 0x10, 0x4c, 0x03, 0x74, 0x24, 0x50),
                     TO(0x45, 0x31, 0xf6, 0x0f, 0x1f, 0x80, 0x00, 0x00, 0x00, 0x00)},
        // mov r12, [rsp+0xb8] -> xor r12d, r12d; nop
        {0xfef36d2, FROM(0x4c, 0x8b, 0xa4, 0x24, 0xb8, 0x00, 0x00, 0x00),
                    TO(0x45, 0x31, 0xe4, 0x0f, 0x1f, 0x44, 0x00, 0x00)},
        // mov rbx, [rsp+0xf0] -> xor ebx, ebx; nop
        {0x1a052e59, FROM(0x48, 0x8b, 0x9c, 0x24, 0xf0, 0x00, 0x00, 0x00),
                     TO(0x31, 0xdb, 0x66, 0x0f, 0x1f, 0x44, 0x00, 0x00)},
        // mov rax, [rsp+0x68] -> xor eax, eax; nop
        {0x1a052e6f, FROM(0x48, 0x8b, 0x44, 0x24, 0x68), TO(0x31, 0xc0, 0x0f, 0x1f, 0x00)},
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [NP_DM_ROW]     = {0xcb8f8b0, 0x44, 0x60aaaeadfc856ec9},     // the whole function
        [NP_HOME_BADGE] = {0xcce8fc0, 0x121, 0xdf45010f4f9c59aa},    // the whole function
        [NP_HOME_COUNT] = {0xccecba0, 0x58, 0x47ae1a1644ed7396},     // the whole function
        [NP_TITLE]      = {0xe04d14e, 0x489, 0xcf70b72da9927198},    // the whole function
        [NP_APP_BADGE]  = {0xccee4d0, 0x405, 0x704cca91d0f8f00d},    // the whole function
     },
     .patch = {
        // mov rax, [rsp+0x28]; add rax, [rsp+0x68] -> xor eax, eax; nop
        {0xcb8f8d5, FROM(0x48, 0x8b, 0x44, 0x24, 0x28, 0x48, 0x03, 0x44, 0x24, 0x68),
                    TO(0x31, 0xc0, 0x0f, 0x1f, 0x84, 0x00, 0x00, 0x00, 0x00, 0x00)},
        // mov rbx, [rsp+0x30]; add rbx, [rsp+0x70] -> xor ebx, ebx; nop
        {0xcce8ff3, FROM(0x48, 0x8b, 0x5c, 0x24, 0x30, 0x48, 0x03, 0x5c, 0x24, 0x70),
                    TO(0x31, 0xdb, 0x0f, 0x1f, 0x84, 0x00, 0x00, 0x00, 0x00, 0x00)},
        // mov rdi, [rsp+0x30]; add rdi, [rsp+0x70] -> xor edi, edi; nop
        {0xccecbc6, FROM(0x48, 0x8b, 0x7c, 0x24, 0x30, 0x48, 0x03, 0x7c, 0x24, 0x70),
                    TO(0x31, 0xff, 0x0f, 0x1f, 0x84, 0x00, 0x00, 0x00, 0x00, 0x00)},
        // mov r15, [rbp+0x2b8] -> xor r15d, r15d; nop
        {0xe04d37d, FROM(0x4c, 0x8b, 0xbd, 0xb8, 0x02, 0x00, 0x00), TO(0x45, 0x31, 0xff, 0x0f, 0x1f, 0x40, 0x00)},
        // mov rbx, [rbp-0x58] -> xor ebx, ebx; nop
        {0xccee745, FROM(0x48, 0x8b, 0x5d, 0xa8), TO(0x31, 0xdb, 0x66, 0x90)},
        // mov rax, [rbp+0x28] -> xor eax, eax; nop
        {0xccee756, FROM(0x48, 0x8b, 0x45, 0x28), TO(0x31, 0xc0, 0x66, 0x90)},
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [NP_DM_ROW]     = {0x10e042e34, 0x15c, 0xd25aea7ff0616581},  // the whole function
        [NP_HOME_BADGE] = {0x10e160998, 0x254, 0x92b737ea0ab7cc08},  // the whole function
        [NP_HOME_COUNT] = {0x10e164d2c, 0x164, 0x9a8086725ceb336c},  // the whole function
        [NP_TITLE]      = {0x1052e7578, 0x410, 0xc78f868377d166e9},  // the whole function
        [NP_APP_BADGE]  = {0x10e165ddc, 0x4f0, 0x6778e9c1ab0cd891},  // the whole function
     },
     .patch = {
        {0x10e042f64, FROM(A64(0x9a893100)), TO(A64(0xaa1f03e0))},   // csel x0, x8, x9, lo -> mov x0, xzr
        {0x10e160ae0, FROM(A64(0x9a893113)), TO(A64(0xaa1f03f3))},   // csel x19, x8, x9, lo -> mov x19, xzr
        {0x10e164e58, FROM(A64(0x9a893113)), TO(A64(0xaa1f03f3))},   // csel x19, x8, x9, lo -> mov x19, xzr
        {0x1052e7774, FROM(A64(0xf941b7f7)), TO(A64(0xaa1f03f7))},   // ldr x23, [sp, #0x368] -> mov x23, xzr
        {0x10e166120, FROM(A64(0x2906218d)), TO(A64(0xf900199f))},   // stp w13, w8, [x12, #0x30] -> str xzr, [x12, #0x30]
     }},
#endif
    {0},
};
