// SPDX-License-Identifier: GPL-3.0-or-later
// CharacterCounter: where Phoenix decides whether the chat bar shows its character count (within a
// tenth of the limit, or past 2000), and where it draws it.

// CC_NEW, count(out, text, len, limit) -> out (macOS: out in x8), fills 0x48 bytes: +0 a tag (2
// nothing, 1 the count, 0 only the Nitro flair), +8 what is left, +0x28 an enum byte (0xff: none),
// +0x30 the limit, +0x38 the count in UTF-16 units, +0x40 whether to show the flair. To find it:
// cmp count, 0x7d1 and the divide by ten (mul 0xcccccccccccccccd, shr 3). Of the variants, the one
// called by the chat composer view ("composer-*" ids); the edit and forward boxes have their own.

// CC_RENDER, render(&count, ..., cx) -> node: the one function loading "length-count" and
// "length-count-value" that the "char-count" builder reaches. With tag 1 its first calls to CC_ITOA
// and CC_COLOR are CC_ITOA_CALL and CC_COLOR_CALL (data): the hooks answer only calls that return
// to where these end.

// CC_ITOA, itoa(out: &mut String {cap, ptr, len}, &i64) -> out (macOS: out in x8). CC_COLOR,
// color(node, rgba u32 0xRRGGBBAA) -> node, sets a node's text colour.

enum { CC_NEW, CC_RENDER, CC_ITOA, CC_COLOR, CC_NFN };
enum { CC_ITOA_CALL, CC_COLOR_CALL, CC_NDATA };

static const struct native_build CC_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [CC_NEW]    = {0x10e1ad1a, 0x40, 0x26bae66e173fa3f2},    // its start only
        [CC_RENDER] = {0x10de6d7e, 0xe24, 0x208c8b07f81fdfca},   // the whole function
        [CC_ITOA]   = {0x10e4f57c, 0x40, 0xff90fae0dedd4444},    // (these: their start only)
        [CC_COLOR]  = {0x10e58ef6, 0x40, 0x3f7a205766c78402},
     },
     .start = {
        [CC_NEW]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x28),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x28
        [CC_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xf8, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x2f8
        [CC_ITOA]   = START(0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x30, 0x48, 0x89, 0xfb, 0x4c, 0x8b, 0x36),   // push r15, r14, rbx; sub rsp, 0x30; mov rbx, rdi; mov r14, [rsi]
        [CC_COLOR]  = START(0x53, 0x48, 0x83, 0xec, 0x20, 0x48, 0x89, 0xfb, 0x48, 0x89, 0x7c, 0x24, 0x08, 0x48, 0x8d, 0x7c, 0x24, 0x10),   // push rbx; sub rsp, 0x20; mov rbx, rdi; mov [rsp + 8], rdi; lea rdi, [rsp + 0x10]
     },
     .data = {
        [CC_ITOA_CALL]  = {0x10de6e31, 0x5, 0x2cdb88715f7b0d7a},   // call CC_ITOA, in CC_RENDER
        [CC_COLOR_CALL] = {0x10de71c9, 0x6, 0xb51afc7f61e6cd84},   // call [rip+x] -> CC_COLOR, in CC_RENDER
     }},
    {"2.0.102170",
     .fn = {
        [CC_NEW]    = {0x10e1b05a, 0x40, 0xa3b0f197101bba54},    // its start only
        [CC_RENDER] = {0x10de70be, 0xe24, 0xbbf622019506c1a3},   // the whole function
        [CC_ITOA]   = {0x10e4f8bc, 0x40, 0x2851d518954fcf96},    // (these: their start only)
        [CC_COLOR]  = {0x10e59236, 0x40, 0x013e44cbb7dfb316},
     },
     .start = {
        [CC_NEW]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x28),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x28
        [CC_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xf8, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x2f8
        [CC_ITOA]   = START(0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x30, 0x48, 0x89, 0xfb, 0x4c, 0x8b, 0x36),   // push r15, r14, rbx; sub rsp, 0x30; mov rbx, rdi; mov r14, [rsi]
        [CC_COLOR]  = START(0x53, 0x48, 0x83, 0xec, 0x20, 0x48, 0x89, 0xfb, 0x48, 0x89, 0x7c, 0x24, 0x08, 0x48, 0x8d, 0x7c, 0x24, 0x10),   // push rbx; sub rsp, 0x20; mov rbx, rdi; mov [rsp + 8], rdi; lea rdi, [rsp + 0x10]
     },
     .data = {
        [CC_ITOA_CALL]  = {0x10de7171, 0x5, 0x2cdb88715f7b0d7a},   // call CC_ITOA, in CC_RENDER
        [CC_COLOR_CALL] = {0x10de7509, 0x6, 0xc7f94469de75c4c6},   // call [rip+x] -> CC_COLOR, in CC_RENDER
     }},
    {"2.0.102204",
     .fn = {
        [CC_NEW]    = {0x10e2139a, 0x40, 0x9a745ba4ded525e5},    // its start only
        [CC_RENDER] = {0x10ded3fe, 0xe24, 0x9dd7b05104faf390},   // the whole function
        [CC_ITOA]   = {0x10e55bfc, 0x40, 0xbbff4f371ae72c28},    // (these: their start only)
        [CC_COLOR]  = {0x10e5f576, 0x40, 0x455c5a6c7733628f},
     },
     .start = {
        [CC_NEW]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x28),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x28
        [CC_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xf8, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x2f8
        [CC_ITOA]   = START(0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x30, 0x48, 0x89, 0xfb, 0x4c, 0x8b, 0x36),   // push r15, r14, rbx; sub rsp, 0x30; mov rbx, rdi; mov r14, [rsi]
        [CC_COLOR]  = START(0x53, 0x48, 0x83, 0xec, 0x20, 0x48, 0x89, 0xfb, 0x48, 0x89, 0x7c, 0x24, 0x08, 0x48, 0x8d, 0x7c, 0x24, 0x10),   // push rbx; sub rsp, 0x20; mov rbx, rdi; mov [rsp + 8], rdi; lea rdi, [rsp + 0x10]
     },
     .data = {
        [CC_ITOA_CALL]  = {0x10ded4b1, 0x5, 0x2cdb88715f7b0d7a},   // call CC_ITOA, in CC_RENDER
        [CC_COLOR_CALL] = {0x10ded849, 0x6, 0x38ce0f25f66510b1},   // call [rip+x] -> CC_COLOR, in CC_RENDER
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [CC_NEW]    = {0x11f5ea03, 0x40, 0x15d96016f4e348eb},    // its start only
        [CC_RENDER] = {0x11f3ca32, 0xe12, 0x71e91f1eb44850ee},   // the whole function
        [CC_ITOA]   = {0x66e7c9, 0x40, 0x276a21e35d8d8708},      // (these: their start only)
        [CC_COLOR]  = {0x11f7b9e2, 0x40, 0x48b5587c775438ba},
     },
     .start = {
        [CC_NEW]    = START(0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xec, 0x48, 0x4c, 0x89, 0xcf),   // push r15, r14, rsi, rdi, rbp, rbx; sub rsp, 0x48; mov rdi, r9
        [CC_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x48, 0x03, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x348
        [CC_ITOA]   = START(0x55, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x68, 0x48, 0x8d, 0x6c, 0x24, 0x60, 0x48, 0xc7, 0x45, 0x00, 0xfe, 0xff, 0xff, 0xff),   // push rbp, rsi, rdi, rbx; sub rsp, 0x68; lea rbp, [rsp + 0x60]; mov qword [rbp], -2
        [CC_COLOR]  = START(0x55, 0x56, 0x48, 0x83, 0xec, 0x48, 0x48, 0x8d, 0x6c, 0x24, 0x40, 0x48, 0xc7, 0x45, 0x00, 0xfe, 0xff, 0xff, 0xff),   // push rbp, rsi; sub rsp, 0x48; lea rbp, [rsp + 0x40]; mov qword [rbp], -2
     },
     .data = {
        [CC_ITOA_CALL]  = {0x11f3cafa, 0x5, 0xa3f0f20356a950a8},   // call CC_ITOA, in CC_RENDER
        [CC_COLOR_CALL] = {0x11f3cf5e, 0x5, 0x1033e62f24fa6add},   // call CC_COLOR, in CC_RENDER
     }},
    {"2.0.102170",
     .fn = {
        [CC_NEW]    = {0x11f642b3, 0x40, 0xaa2e5a42fe07bcdc},    // its start only
        [CC_RENDER] = {0x11f422e2, 0xe12, 0x15058ba763e042b3},   // the whole function
        [CC_ITOA]   = {0x66e7c9, 0x40, 0x276a21e35d8d8708},      // (these: their start only)
        [CC_COLOR]  = {0x11f81292, 0x40, 0x21a148a42bab99d9},
     },
     .start = {
        [CC_NEW]    = START(0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xec, 0x48, 0x4c, 0x89, 0xcf),   // push r15, r14, rsi, rdi, rbp, rbx; sub rsp, 0x48; mov rdi, r9
        [CC_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x48, 0x03, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x348
        [CC_ITOA]   = START(0x55, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x68, 0x48, 0x8d, 0x6c, 0x24, 0x60, 0x48, 0xc7, 0x45, 0x00, 0xfe, 0xff, 0xff, 0xff),   // push rbp, rsi, rdi, rbx; sub rsp, 0x68; lea rbp, [rsp + 0x60]; mov qword [rbp], -2
        [CC_COLOR]  = START(0x55, 0x56, 0x48, 0x83, 0xec, 0x48, 0x48, 0x8d, 0x6c, 0x24, 0x40, 0x48, 0xc7, 0x45, 0x00, 0xfe, 0xff, 0xff, 0xff),   // push rbp, rsi; sub rsp, 0x48; lea rbp, [rsp + 0x40]; mov qword [rbp], -2
     },
     .data = {
        [CC_ITOA_CALL]  = {0x11f423aa, 0x5, 0x55c559644169b05d},   // call CC_ITOA, in CC_RENDER
        [CC_COLOR_CALL] = {0x11f4280e, 0x5, 0x1033e62f24fa6add},   // call CC_COLOR, in CC_RENDER
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [CC_NEW]    = {0x106228ed4, 0x40, 0x1813710413d3b3b6},   // its start only
        [CC_RENDER] = {0x10620dd84, 0xb78, 0x3bc0fdf5f2f9ba29},  // the whole function
        [CC_ITOA]   = {0x10623b5ac, 0x40, 0xfbcc45574541c29b},   // (these: their start only)
        [CC_COLOR]  = {0x10623ebac, 0x40, 0x9e99fdbc79f65e2d},
     },
     .start = {
        [CC_NEW]    = START(A64(0xd10183ff), A64(0xa9025ff8), A64(0xa90357f6), A64(0xa9044ff4)),   // sub sp, sp, #0x60; stp x24, x23 / x22, x21 / x20, x19
        [CC_RENDER] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
        [CC_ITOA]   = START(A64(0xd10183ff), A64(0xa90357f6), A64(0xa9044ff4), A64(0xa9057bfd)),   // sub sp, sp, #0x60; stp x22, x21 / x20, x19 / x29, x30
        [CC_COLOR]  = START(A64(0xd10103ff), A64(0xa9024ff4), A64(0xa9037bfd), A64(0x9100c3fd)),   // sub sp, sp, #0x40; stp x20, x19 / x29, x30; add x29, sp, #0x30
     },
     .data = {
        [CC_ITOA_CALL]  = {0x10620ddf0, 0x4, 0x04b0eae0a8393255},   // bl CC_ITOA, in CC_RENDER
        [CC_COLOR_CALL] = {0x10620e06c, 0x4, 0x61dc7346d9a5fbb3},   // bl CC_COLOR, in CC_RENDER
     }},
    {"2.0.102170",
     .fn = {
        [CC_NEW]    = {0x106228ed4, 0x40, 0x594be9c7d5101101},   // its start only
        [CC_RENDER] = {0x10620dd84, 0xb78, 0x025d7f798530a294},  // the whole function
        [CC_ITOA]   = {0x10623b5ac, 0x40, 0xfbcc45574541c29b},   // (these: their start only)
        [CC_COLOR]  = {0x10623ebac, 0x40, 0x9e99fdbc79f65e2d},
     },
     .start = {
        [CC_NEW]    = START(A64(0xd10183ff), A64(0xa9025ff8), A64(0xa90357f6), A64(0xa9044ff4)),   // sub sp, sp, #0x60; stp x24, x23 / x22, x21 / x20, x19
        [CC_RENDER] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
        [CC_ITOA]   = START(A64(0xd10183ff), A64(0xa90357f6), A64(0xa9044ff4), A64(0xa9057bfd)),   // sub sp, sp, #0x60; stp x22, x21 / x20, x19 / x29, x30
        [CC_COLOR]  = START(A64(0xd10103ff), A64(0xa9024ff4), A64(0xa9037bfd), A64(0x9100c3fd)),   // sub sp, sp, #0x40; stp x20, x19 / x29, x30; add x29, sp, #0x30
     },
     .data = {
        [CC_ITOA_CALL]  = {0x10620ddf0, 0x4, 0x04b0eae0a8393255},   // bl CC_ITOA, in CC_RENDER
        [CC_COLOR_CALL] = {0x10620e06c, 0x4, 0x61dc7346d9a5fbb3},   // bl CC_COLOR, in CC_RENDER
     }},
#endif
    {0},
};
