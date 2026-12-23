// SPDX-License-Identifier: GPL-3.0-or-later
// RoleColorEverywhere: the markup walk and its text run push (mentions.h says what they do).

// RCE_WALK  the one function loading both UNKNOWN_GAME_PLACEHOLDER and CHANNEL_BROWSER_TITLE. For a
//           user mention it calls the resolver's slot 0x40 (the name) and, for plain text, 0x50
//           (the colour, stored at style +0x20) with (data, user). A role mention writes 0 at style
//           +0x28 and its colour at +0x3c.
// RCE_RUN   the callee it hands a link of kind 6 ({6, user id}, built on its stack just before); on
//           Linux called through a pointer

enum { RCE_WALK, RCE_RUN, RCE_NFN };
enum { RCE_NDATA };

static const struct native_build RCE_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [RCE_WALK] = {0x12757604, 0x3d3f, 0xab7835112d540921},   // the whole function
        [RCE_RUN] = {0x1404d03a, 0xba, 0xe233c381d9a13996},      // the whole function
     },
     .start = {
        [RCE_WALK] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x05, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x5a8
        [RCE_RUN] = START(0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x50, 0x4d, 0x89, 0xc6, 0x48, 0x89, 0xfb),   // push r15; push r14; push rbx; sub rsp, 0x50; mov r14, r8; mov rbx, rdi
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [RCE_WALK] = {0xe0672d5, 0x3d00, 0x7fbe7541b0a87910},    // the whole function
        [RCE_RUN] = {0xa0dabd3, 0x9e, 0x3e6636eea69c65af},       // the whole function
     },
     .start = {
        [RCE_WALK] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x05, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x5c8
        [RCE_RUN] = START(0x55, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x80, 0x00, 0x00, 0x00, 0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push rbp, r14, rsi, rdi, rbx; sub rsp, 0x80; lea rbp, [rsp + 0x80]
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [RCE_WALK] = {0x107ae8a14, 0x2d7c, 0x0a47b53bb1c2dae1},  // the whole function
        [RCE_RUN] = {0x109225f94, 0xc4, 0xdd68a77d6388b701},     // the whole function
     },
     .start = {
        [RCE_WALK] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
        [RCE_RUN] = START(A64(0xd10203ff), A64(0xa90557f6), A64(0xa9064ff4), A64(0xa9077bfd)),    // sub sp, sp, #0x80; stp x22, x21 / x20, x19 / x29, x30
     }},
#endif
    {0},
};
