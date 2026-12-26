// SPDX-License-Identifier: GPL-3.0-or-later
// MentionAvatars: where Phoenix builds a message's styled text and draws its custom emojis. More in
// docs/native-plugins.md ("Mentions").

// MA_WALK, MA_RUN  the same rows as in role_color_everywhere (mentions.h hooks them)
// MA_INLINE   inline(builder, &item, &style): the walk's one callee that stores U+FFFC (0xbcbfef)
//             in the text. The 0x48-byte item goes into the builder's inline list (+0x60, entries
//             0x50: the text offset, then the item). A custom emoji's is {u64::MAX, name: String,
//             id, animated: u8 at +0x28}.
// MA_URL      url(out, &media, id, animated, &options) -> out (a String): the wrapper that only
//             reorders arguments for the one function loading "/emojis/<id>.webp?size="
// MA_DEALLOC  __rust_dealloc(ptr, size, align), right after __rust_alloc; frees the String we
//             replace

// MA_CONTENT  a builder of a message's content, (out, ...) with six more arguments. It calls the
//             paragraph walker for each paragraph, and itself for quotes and lists. Entered from
//             outside only by the message preparation, for one kind of content.
// MA_PREP     where that preparation builds an ordinary message's text, through the generic markup
//             builder (Linux 0x12760bcf, Windows 0xdb68305, macOS 0x107b13e30). That one also
//             builds text drawn without inline pictures, so the preparation's own call is hooked.
//             Windows inlined it: there the builder is hooked, and counted only when it returns to
//             one of the two calls MA_D_SITE1 and MA_D_SITE2 (their ends are the return addresses).

// The walk's other entries, where no avatar may go: system messages (Linux 0x12761089), reply
// previews (0x1276d2bc), channel topics and thread titles (0x127609e2, 0x12760e5b), held messages.

// macOS: MA_URL is the 20-byte function that reaches the emoji URL builder by a plain b. It,
// MA_CONTENT and MA_PREP take out in x8 (MA_PREP also one stack argument), hence the stubs.
enum { MA_WALK, MA_RUN, MA_INLINE, MA_URL, MA_DEALLOC, MA_CONTENT, MA_PREP, MA_NFN };
enum { MA_NDATA, MA_D_SITE1 = MA_NDATA, MA_D_SITE2 };   // the sites: Windows only

static const struct native_build MA_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [MA_WALK]    = {0x12757604, 0x3d3f, 0xab7835112d540921},   // whole
        [MA_RUN]     = {0x1404d03a, 0xba,   0xe233c381d9a13996},   // whole
        [MA_INLINE]  = {0x1404ced1, 0xa1,   0xf28fe77033ec3103},   // whole
        [MA_URL]     = {0x190c856e, 0x2b,   0x7537faf31e5432f7},   // whole
        [MA_DEALLOC] = {0xfde41a5,  0x2d,   0x2f57e32cd23f58e5},   // whole
        [MA_CONTENT] = {0x12755d12, 0x40,   0xff3f76293809e9b1},
        [MA_PREP]    = {0x1274dc5f, 0x40,   0x5b3ed890a3c70748},
     },
     .start = {
        [MA_WALK] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x05, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x5a8
        [MA_RUN]  = START(0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x50, 0x4d, 0x89, 0xc6, 0x48, 0x89, 0xfb),   // push r15; push r14; push rbx; sub rsp, 0x50; mov r14, r8; mov rbx, rdi
        [MA_URL]  = START(0x53, 0x48, 0x83, 0xec, 0x10, 0x41, 0x89, 0xc9, 0x48, 0x89, 0xd0, 0x48, 0x89, 0xfb),   // push rbx; sub rsp, 0x10; mov r9d, ecx; mov rax, rdx; mov rbx, rdi
        [MA_CONTENT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xe8, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x2e8
        [MA_PREP]    = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x78, 0x4c, 0x89, 0xc8),   // push r15, r14, r12, rbx; sub rsp, 0x78; mov rax, r9
     }},
    {"2.0.102170",
     .fn = {
        [MA_WALK]    = {0x12757944, 0x3d3f, 0xa8730f56c18ec9cc},   // whole
        [MA_RUN]     = {0x1404d37a, 0xba,   0x4b0bc58bd190a4d4},   // whole
        [MA_INLINE]  = {0x1404d211, 0xa1,   0x5961a767c70884c9},   // whole
        [MA_URL]     = {0x190c8a8e, 0x2b,   0x7537faf31e5432f7},   // whole
        [MA_DEALLOC] = {0xfde44e5,  0x2d,   0x72c977ff183f9949},   // whole
        [MA_CONTENT] = {0x12756052, 0x40,   0xff3f76293809e9b1},
        [MA_PREP]    = {0x1274df9f, 0x40,   0x5b3ed890a3c70748},
     },
     .start = {
        [MA_WALK] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x05, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x5a8
        [MA_RUN]  = START(0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x50, 0x4d, 0x89, 0xc6, 0x48, 0x89, 0xfb),   // push r15; push r14; push rbx; sub rsp, 0x50; mov r14, r8; mov rbx, rdi
        [MA_URL]  = START(0x53, 0x48, 0x83, 0xec, 0x10, 0x41, 0x89, 0xc9, 0x48, 0x89, 0xd0, 0x48, 0x89, 0xfb),   // push rbx; sub rsp, 0x10; mov r9d, ecx; mov rax, rdx; mov rbx, rdi
        [MA_CONTENT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xe8, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x2e8
        [MA_PREP]    = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x78, 0x4c, 0x89, 0xc8),   // push r15, r14, r12, rbx; sub rsp, 0x78; mov rax, r9
     }},
    {"2.0.102204",
     .fn = {
        [MA_WALK]    = {0x1275dc84, 0x3d3f, 0xaf4bb3635bac6dc9},   // whole
        [MA_RUN]     = {0x140569fa, 0xba,   0x9c130b6c34859678},   // whole
        [MA_INLINE]  = {0x14056891, 0xa1,   0x379d3c077ea21fd3},   // whole
        [MA_URL]     = {0x190d1fce, 0x2b,   0x7537faf31e5432f7},   // whole
        [MA_DEALLOC] = {0xfdea825,  0x2d,   0xaa74eb0aca2d7d99},   // whole
        [MA_CONTENT] = {0x1275c392, 0x40,   0xff3f76293809e9b1},
        [MA_PREP]    = {0x127542df, 0x40,   0x5b3ed890a3c70748},
     },
     .start = {
        [MA_WALK] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x05, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x5a8
        [MA_RUN]  = START(0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x50, 0x4d, 0x89, 0xc6, 0x48, 0x89, 0xfb),   // push r15; push r14; push rbx; sub rsp, 0x50; mov r14, r8; mov rbx, rdi
        [MA_URL]  = START(0x53, 0x48, 0x83, 0xec, 0x10, 0x41, 0x89, 0xc9, 0x48, 0x89, 0xd0, 0x48, 0x89, 0xfb),   // push rbx; sub rsp, 0x10; mov r9d, ecx; mov rax, rdx; mov rbx, rdi
        [MA_CONTENT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xe8, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x2e8
        [MA_PREP]    = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x78, 0x4c, 0x89, 0xc8),   // push r15, r14, r12, rbx; sub rsp, 0x78; mov rax, r9
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [MA_WALK]    = {0xe0672d5,  0x3d00, 0x7fbe7541b0a87910},   // whole
        [MA_RUN]     = {0xa0dabd3,  0x9e,   0x3e6636eea69c65af},   // whole
        [MA_INLINE]  = {0xa0daa2c,  0x98,   0x42467a2278ee6cb6},   // whole
        [MA_URL]     = {0xf3d4401,  0x3b,   0xc195917bff5f98e4},   // whole
        [MA_DEALLOC] = {0x6990220,  0x40,   0x11f49a13cc7549c7},
        [MA_CONTENT] = {0xe065545,  0x40,   0x9f907d1ab9cf9e2b},
        [MA_PREP]    = {0xdb68305,  0x40,   0x10656125fd2efad7},   // the generic builder: see MA_D_SITE*
     },
     .start = {
        [MA_WALK] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x05, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x5c8
        [MA_RUN]  = START(0x55, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x80, 0x00, 0x00, 0x00, 0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push rbp, r14, rsi, rdi, rbx; sub rsp, 0x80; lea rbp, [rsp + 0x80]
        [MA_URL]  = START(0x56, 0x48, 0x83, 0xec, 0x40, 0x48, 0x89, 0xce, 0x48, 0x8b, 0x4c, 0x24, 0x70, 0x48, 0x8b, 0x42, 0x08),   // push rsi; sub rsp, 0x40; mov rsi, rcx; mov rcx, qword ptr [rsp + 0x70]; mov rax, qword ptr [rdx + 8]
        [MA_CONTENT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x38, 0x03, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x338
        [MA_PREP]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x01, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x1a8
     },
     .data = {
        [MA_D_SITE1] = {0xdb73ace, 0x5, 0xdd69d5312bedeb13},   // call MA_PREP, in the preparation
        [MA_D_SITE2] = {0xdb73b50, 0x5, 0x43df526d09ee100c},   // and the other one
     }},
    {"2.0.102170",
     .fn = {
        [MA_WALK]    = {0xe087ff5,  0x3d00, 0x01ff0d77d2571211},   // whole
        [MA_RUN]     = {0xa0dabd3,  0x9e,   0x3e6636eea69c65af},   // whole
        [MA_INLINE]  = {0xa0daa2c,  0x98,   0x42467a2278ee6cb6},   // whole
        [MA_URL]     = {0xf3e7251,  0x3b,   0xc195917bff5f98e4},   // whole
        [MA_DEALLOC] = {0x6990220,  0x40,   0xe683296a838c7a67},
        [MA_CONTENT] = {0xe086265,  0x40,   0x9f907d1ab9cf9e2b},
        [MA_PREP]    = {0xdb72be5,  0x40,   0x10656125fd2efad7},   // the generic builder: see MA_D_SITE*
     },
     .start = {
        [MA_WALK] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x05, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x5c8
        [MA_RUN]  = START(0x55, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x80, 0x00, 0x00, 0x00, 0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push rbp, r14, rsi, rdi, rbx; sub rsp, 0x80; lea rbp, [rsp + 0x80]
        [MA_URL]  = START(0x56, 0x48, 0x83, 0xec, 0x40, 0x48, 0x89, 0xce, 0x48, 0x8b, 0x4c, 0x24, 0x70, 0x48, 0x8b, 0x42, 0x08),   // push rsi; sub rsp, 0x40; mov rsi, rcx; mov rcx, qword ptr [rsp + 0x70]; mov rax, qword ptr [rdx + 8]
        [MA_CONTENT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x38, 0x03, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x338
        [MA_PREP]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x01, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x1a8
     },
     .data = {
        [MA_D_SITE1] = {0xdb7e3ae, 0x5, 0xdd69d5312bedeb13},   // call MA_PREP, in the preparation
        [MA_D_SITE2] = {0xdb7e430, 0x5, 0x43df526d09ee100c},   // and the other one
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [MA_WALK]    = {0x107ae8a14, 0x2d7c, 0x0a47b53bb1c2dae1},   // whole
        [MA_RUN]     = {0x109225f94, 0xc4,   0xdd68a77d6388b701},   // whole
        [MA_INLINE]  = {0x109225de8, 0xd4,   0x5068a2555da9098e},   // whole
        [MA_URL]     = {0x10d32d670, 0x14,   0xa9aade101ef128c1},   // whole
        [MA_DEALLOC] = {0x1050630c8, 0x4c,   0xecded33f6dbd295c},   // whole
        [MA_CONTENT] = {0x107ae7824, 0x40,   0xfa0e5f478326f529},
        [MA_PREP]    = {0x107b0d21c, 0x40,   0x1d7f77b72d502696},
     },
     .start = {
        [MA_WALK] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
        [MA_RUN]  = START(A64(0xd10203ff), A64(0xa90557f6), A64(0xa9064ff4), A64(0xa9077bfd)),   // sub sp, sp, #0x80; stp x22, x21 / x20, x19 / x29, x30
        [MA_URL]  = START(A64(0xaa0303e5), A64(0xaa0203e4), A64(0xaa0103e3), A64(0xa9408801)),   // mov x5, x3; mov x4, x2; mov x3, x1; ldp x1, x2, [x0, #8]
        [MA_CONTENT] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
        [MA_PREP]    = START(A64(0xd10203ff), A64(0xa90557f6), A64(0xa9064ff4), A64(0xa9077bfd)),   // sub sp, sp, #0x80; stp x22, x21 / x20, x19 / x29, x30
     }},
    {"2.0.102170",
     .fn = {
        [MA_WALK]    = {0x107ae8a14, 0x2d7c, 0xcbd6ef0d3ddef2e9},   // whole
        [MA_RUN]     = {0x109225f94, 0xc4,   0x694180b59df22b43},   // whole
        [MA_INLINE]  = {0x109225de8, 0xd4,   0xa8d405da1697c136},   // whole
        [MA_URL]     = {0x10d32e0b0, 0x14,   0xa9aade101ef128c1},   // whole
        [MA_DEALLOC] = {0x1050630c8, 0x4c,   0x7679fd45eb4f62b3},   // whole
        [MA_CONTENT] = {0x107ae7824, 0x40,   0xfa0e5f478326f529},
        [MA_PREP]    = {0x107b0d21c, 0x40,   0x1d7f77b72d502696},
     },
     .start = {
        [MA_WALK] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
        [MA_RUN]  = START(A64(0xd10203ff), A64(0xa90557f6), A64(0xa9064ff4), A64(0xa9077bfd)),   // sub sp, sp, #0x80; stp x22, x21 / x20, x19 / x29, x30
        [MA_URL]  = START(A64(0xaa0303e5), A64(0xaa0203e4), A64(0xaa0103e3), A64(0xa9408801)),   // mov x5, x3; mov x4, x2; mov x3, x1; ldp x1, x2, [x0, #8]
        [MA_CONTENT] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
        [MA_PREP]    = START(A64(0xd10203ff), A64(0xa90557f6), A64(0xa9064ff4), A64(0xa9077bfd)),   // sub sp, sp, #0x80; stp x22, x21 / x20, x19 / x29, x30
     }},
#endif
    {0},
};
