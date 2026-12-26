// SPDX-License-Identifier: GPL-3.0-or-later
// NoServerTags: where Phoenix builds a message's header and a reply's preview.

// NST_REPLY     ReplyTimestamp's RT_REPLY. Before it builds the tag, its code compares the preview's +0x270 with -1, and it
//               takes the author's id from +0x8 if +0x0 isn't 0. Read in 2.0.102170 on every OS and in 2.0.102204 on
//               Linux, so there is no row for older builds. The search in a new build compares the whole function, so
//               where it finds it, these places are the same.
// NST_HEAD      the header's builder: the one function that uses the row's +0x6c0, +0x7c8, +0x7e0, +0x7f8 and +0x801 and
//               is as long as this. It gives the row's +0x6c0 to the name's builder, which compares +0xc0 there, the
//               tag, with -1. The step from the message to its author (chat_rows.h) is in its caller, the row's builder.

enum { NST_REPLY, NST_HEAD, NST_NFN };
enum { NST_NDATA };

static const struct native_build NST_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.102170",
     .fn = {
        [NST_REPLY] = {0x111a24c9, 0x40, 0x2ad7665762901ff4},   // its start only
        [NST_HEAD]  = {0x11336476, 0x40, 0x011de8faaec74e6c},   // its start only
     },
     .start = {
        [NST_REPLY] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x1000
        [NST_HEAD]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x08, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x8d8
     }},
    {"2.0.102204",
     .fn = {
        [NST_REPLY] = {0x111a8809, 0x40, 0x2ad7665762901ff4},   // its start only
        [NST_HEAD]  = {0x1133c7b6, 0x40, 0x011de8faaec74e6c},   // its start only
     },
     .start = {
        [NST_REPLY] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x1000
        [NST_HEAD]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x08, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x8d8
     }},
#elif NATIVE_WINDOWS
    {"2.0.102170",
     .fn = {
        [NST_REPLY] = {0x7dc7053, 0x40, 0x9a718cc1eec0cb85},   // its start only
        [NST_HEAD]  = {0x7f86b50, 0x40, 0x740dd4baffc5c818},   // its start only
     },
     .start = {
        [NST_REPLY] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0x78, 0x24, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; mov eax, 0x2478
        [NST_HEAD]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x78, 0x09, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x978
     }},
#elif NATIVE_MAC
    {"2.0.102170",
     .fn = {
        [NST_REPLY] = {0x106618b08, 0x40, 0xb17098596e8eb12f},   // its start only
        [NST_HEAD]  = {0x1067536d0, 0x40, 0xc59ac9f1730ec001},   // its start only
     },
     .start = {
        [NST_REPLY] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [NST_HEAD]  = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
     }},
#endif
    {0},
};
