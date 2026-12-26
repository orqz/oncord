// SPDX-License-Identifier: GPL-3.0-or-later
// TypingTweaks: where the "... is typing" lines are made.

// TT_LINE, typing_line(out, line, .., ..), the line above the message box (macOS: out in x8). line
// + 8 / + 0x10 is the list of names, each an Arc<str> (pointer, length; the text is 16 bytes after
// the pointer); line + 0x18 / + 0x1c says whether there is a widest width, and which. To find it:
// the keys ONE_USER_TYPING .. MULTIPLE_USERS_TYPING_STRONG sit in a table of 32-bit offsets (Linux
// 0x43bfad4, Windows 0x1711b9c0) or pointers (macOS 0x11a1365f0), so no code loads them. The
// function using the table has three callers, two of them in TT_LINE.

// TT_TEXT, typing_text(out, names, count, intl, intl vtable), the line without bold, for a list of
// channels: the one function loading SEVERAL_USERS_TYPING. It only reads each name's pointer and
// length (+8, +0x10 of a 0x18-byte String).

enum { TT_LINE, TT_TEXT, TT_NFN };
enum { TT_NDATA };

static const struct native_build TT_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [TT_LINE] = {0xe9df9ca, 0x253, 0x41fd3b7cd76ba291},   // whole
        [TT_TEXT] = {0x162e2c60, 0x130, 0xf7b2984afa8ddd59},   // whole
     },
     .start = {
        [TT_LINE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x98, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x98
        [TT_TEXT] = START(0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x60, 0x48, 0x89, 0xfb, 0x48, 0x8d, 0x42, 0xff),   // push r15; push r14; push rbx; sub rsp, 0x60; mov rbx, rdi; lea rax, [rdx - 1]
     }},
    {"2.0.102170",
     .fn = {
        [TT_LINE] = {0xe9dfd0a, 0x253, 0x5b80256cb5e8ed51},   // whole
        [TT_TEXT] = {0x162e2fa0, 0x130, 0x676114d7e3f3066b},   // whole
     },
     .start = {
        [TT_LINE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x98, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x98
        [TT_TEXT] = START(0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x60, 0x48, 0x89, 0xfb, 0x48, 0x8d, 0x42, 0xff),   // push r15; push r14; push rbx; sub rsp, 0x60; mov rbx, rdi; lea rax, [rdx - 1]
     }},
    {"2.0.102204",
     .fn = {
        [TT_LINE] = {0xe9e1cca, 0x253, 0x2056419dcf35a5d6},   // whole
        [TT_TEXT] = {0x162ec5f0, 0x130, 0xd4437d98cd6ba6c9},   // whole
     },
     .start = {
        [TT_LINE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x98, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x98
        [TT_TEXT] = START(0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x60, 0x48, 0x89, 0xfb, 0x48, 0x8d, 0x42, 0xff),   // push r15; push r14; push rbx; sub rsp, 0x60; mov rbx, rdi; lea rax, [rdx - 1]
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [TT_LINE] = {0x64ea979, 0x1f2, 0xdfdb13efdca35ea8},   // whole
        [TT_TEXT] = {0xf484e30, 0x12a, 0xb5c8ae480a68904e},    // whole
     },
     .start = {
        [TT_LINE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xb8
        [TT_TEXT] = START(0x55, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x98, 0x00, 0x00, 0x00, 0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push rbp; push rsi; push rdi; push rbx; sub rsp, 0x98; lea rbp, [rsp + 0x80]
     }},
    {"2.0.102170",
     .fn = {
        [TT_LINE] = {0x64ea979, 0x1f2, 0x99829fa14bb17d7e},   // whole
        [TT_TEXT] = {0xf497c80, 0x12a, 0x8c4bc808d476ce94},    // whole
     },
     .start = {
        [TT_LINE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xb8
        [TT_TEXT] = START(0x55, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x98, 0x00, 0x00, 0x00, 0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push rbp; push rsi; push rdi; push rbx; sub rsp, 0x98; lea rbp, [rsp + 0x80]
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [TT_LINE] = {0x10399fa20, 0x1f4, 0x38578a0789e40cef},   // whole
        [TT_TEXT] = {0x10a7e4ef8, 0x154, 0xde621adf8f96e0de},  // whole
     },
     .start = {
        [TT_LINE] = START(A64(0xd10383ff), A64(0x6d0823e9), A64(0xa90967fa), A64(0xa90a5ff8)),   // sub sp, sp, #0xe0; stp d9, d8 / x26, x25 / x24, x23
        [TT_TEXT] = START(A64(0xd10243ff), A64(0xa90657f6), A64(0xa9074ff4), A64(0xa9087bfd)),   // sub sp, sp, #0x90; stp x22, x21 / x20, x19 / x29, x30
     }},
    {"2.0.102170",
     .fn = {
        [TT_LINE] = {0x10399fa20, 0x1f4, 0x12d1c8f1277e2634},   // whole
        [TT_TEXT] = {0x10a7e4ef8, 0x154, 0xecaf39d6350b293c},  // whole
     },
     .start = {
        [TT_LINE] = START(A64(0xd10383ff), A64(0x6d0823e9), A64(0xa90967fa), A64(0xa90a5ff8)),   // sub sp, sp, #0xe0; stp d9, d8 / x26, x25 / x24, x23
        [TT_TEXT] = START(A64(0xd10243ff), A64(0xa90657f6), A64(0xa9074ff4), A64(0xa9087bfd)),   // sub sp, sp, #0x90; stp x22, x21 / x20, x19 / x29, x30
     }},
#endif
    {0},
};
