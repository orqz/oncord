// SPDX-License-Identifier: GPL-3.0-or-later
// AnonymiseFileNames: what adds a button to the bar of a file above the chat bar
#include "../../preload/native/chat_bar.h"

enum { AFN_APPEND, AFN_NFN };

static const struct native_build AFN_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [AFN_APPEND] = {0x12e04d53, 0x40, 0x6a93e6f811c65e8f},
     },
     .start = {
        [AFN_APPEND] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x50, 0x49, 0x89, 0xd7, 0x48, 0x89, 0xf3),   // push r15; push r14; push r12; push rbx; push rax; mov r15, rdx; mov rbx, rsi
     }},
    {"2.0.102170",
     .fn = {
        [AFN_APPEND] = {0x12e05093, 0x40, 0xce0ae155af4cff75},
     },
     .start = {
        [AFN_APPEND] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x50, 0x49, 0x89, 0xd7, 0x48, 0x89, 0xf3),   // push r15; push r14; push r12; push rbx; push rax; mov r15, rdx; mov rbx, rsi
     }},
    {"2.0.102204",
     .fn = {
        [AFN_APPEND] = {0x12e0b3d3, 0x40, 0xc61b567e2a3d16b4},
     },
     .start = {
        [AFN_APPEND] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x50, 0x49, 0x89, 0xd7, 0x48, 0x89, 0xf3),   // push r15; push r14; push r12; push rbx; push rax; mov r15, rdx; mov rbx, rsi
     }},
    {"2.0.102217",
     .fn = {
        [AFN_APPEND] = {0x1383c798, 0x40, 0xc108387e23ccca01},
     },
     .start = {
        [AFN_APPEND] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x50, 0x49, 0x89, 0xd7, 0x48, 0x89, 0xf3),   // push r15; push r14; push r12; push rbx; push rax; mov r15, rdx; mov rbx, rsi
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [AFN_APPEND] = {0x97f35ae, 0x40, 0x9ea2619cbbabacfb},
     },
     .start = {
        [AFN_APPEND] = START(0x55, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x40, 0x48, 0x8d, 0x6c, 0x24, 0x40),   // push rbp; push r14; push rsi; push rdi; push rbx; sub rsp, 0x40; lea rbp, [rsp + 0x40]
     }},
    {"2.0.102170",
     .fn = {
        [AFN_APPEND] = {0x97f35ae, 0x40, 0x9ea2619cbbabacfb},
     },
     .start = {
        [AFN_APPEND] = START(0x55, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x40, 0x48, 0x8d, 0x6c, 0x24, 0x40),   // push rbp; push r14; push rsi; push rdi; push rbx; sub rsp, 0x40; lea rbp, [rsp + 0x40]
     }},
    {"2.0.102217",
     .fn = {
        [AFN_APPEND] = {0xa436d4a, 0x40, 0x9dd6979cbafea259},
     },
     .start = {
        [AFN_APPEND] = START(0x55, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x40, 0x48, 0x8d, 0x6c, 0x24, 0x40),   // push rbp; push r14; push rsi; push rdi; push rbx; sub rsp, 0x40; lea rbp, [rsp + 0x40]
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [AFN_APPEND] = {0x108094560, 0x40, 0xbb6f3c569f23cdd6},   // out in x8
     },
     .start = {
        [AFN_APPEND] = START(A64(0xa9bd57f6), A64(0xa9014ff4), A64(0xa9027bfd), A64(0x910083fd)),   // stp x22, x21, [sp, #-0x30]!; stp x20, x19; stp x29, x30; add x29, sp, #0x20
     }},
    {"2.0.102170",
     .fn = {
        [AFN_APPEND] = {0x108094584, 0x40, 0x0271996f088591fd},   // out in x8
     },
     .start = {
        [AFN_APPEND] = START(A64(0xa9bd57f6), A64(0xa9014ff4), A64(0xa9027bfd), A64(0x910083fd)),   // stp x22, x21, [sp, #-0x30]!; stp x20, x19; stp x29, x30; add x29, sp, #0x20
     }},
    {"2.0.102217",
     .fn = {
        [AFN_APPEND] = {0x10875fc64, 0x40, 0xfb8e973350079847},   // out in x8
     },
     .start = {
        [AFN_APPEND] = START(A64(0xa9bd57f6), A64(0xa9014ff4), A64(0xa9027bfd), A64(0x910083fd)),   // stp x22, x21, [sp, #-0x30]!; stp x20, x19; stp x29, x30; add x29, sp, #0x20
     }},
#endif
    {0},
};
