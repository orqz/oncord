// SPDX-License-Identifier: GPL-3.0-or-later
// IrcColors: where Phoenix makes the author's name of a message header.

// IRC_NAME, producer(id, name, ?, &Option<Hsla>, ...) -> node. The header builders of the display
// modes (two on each OS) load the element id template "\x0fheader-app-tag-\xc0", formatted with the
// message id. The first call each makes is to the producer, which only those two call. It takes 10
// words, no floats (Windows 4 + 6 on the stack, Linux 6 + 4, macOS 8 + 2).

enum { IRC_NAME, IRC_NFN };
enum { IRC_NDATA };

static const struct native_build IRC_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [IRC_NAME] = {0xe712526, 0x40, 0x2f30bd423b6ce8d7},   // its start only
     },
     .start = {
        [IRC_NAME] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x98, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x298
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [IRC_NAME] = {0x5f09d35, 0x40, 0x6319c2d977aa87fa},   // its start only
     },
     .start = {
        [IRC_NAME] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xe8, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x2e8
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [IRC_NAME] = {0x103ae4b88, 0x40, 0x898e4f4e5fc2d201},   // its start only
     },
     .start = {
        [IRC_NAME] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
     }},
#endif
    {0},
};
