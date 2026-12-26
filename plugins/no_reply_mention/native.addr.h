// SPDX-License-Identifier: GPL-3.0-or-later
// NoReplyMention: where Phoenix starts a reply.

// NRM_START, start_reply(&pane {weak pane, window, app}, message id, ping: bool, offer the switch:
// bool). To find it: the command runner (message_click_actions/native.addr.h) makes two bools for
// command 0, Reply: ping = !(shift || your own message), offer = !(DM || your own message), a DM
// being one of the channel types in the bit mask 0x4000a. The call after that is this function, and
// the runner is its only caller.

enum { NRM_START, NRM_NFN };
enum { NRM_NDATA };

static const struct native_build NRM_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [NRM_START] = {0xea49aba, 0x40, 0x7c88a502da86af16},
     },
     .start = {
        [NRM_START] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xb8
     }},
    {"2.0.102170",
     .fn = {
        [NRM_START] = {0xea49dfa, 0x40, 0x9b03c3e103dd5161},
     },
     .start = {
        [NRM_START] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xb8
     }},
    {"2.0.102204",
     .fn = {
        [NRM_START] = {0xea4bdba, 0x40, 0x8e40bbcebc572436},
     },
     .start = {
        [NRM_START] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xb8
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [NRM_START] = {0x6172b34, 0x40, 0x51f53bad49bd19a5},
     },
     .start = {
        [NRM_START] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xe0, 0x00, 0x00, 0x00),   // push r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xe0
     }},
    {"2.0.102170",
     .fn = {
        [NRM_START] = {0x6172b34, 0x40, 0x51f53bad49bd19a5},
     },
     .start = {
        [NRM_START] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xe0, 0x00, 0x00, 0x00),   // push r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xe0
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [NRM_START] = {0x103c8edd8, 0x40, 0x98376eaed73f979d},
     },
     .start = {
        [NRM_START] = START(A64(0xd103c3ff), A64(0xa90b5ff8), A64(0xa90c57f6), A64(0xa90d4ff4)),   // sub sp, sp, #0xf0; stp x24, x23 / x22, x21 / x20, x19
     }},
    {"2.0.102170",
     .fn = {
        [NRM_START] = {0x103c8edd8, 0x40, 0x98376eaed73f979d},
     },
     .start = {
        [NRM_START] = START(A64(0xd103c3ff), A64(0xa90b5ff8), A64(0xa90c57f6), A64(0xa90d4ff4)),   // sub sp, sp, #0xf0; stp x24, x23 / x22, x21 / x20, x19
     }},
#endif
    {0},
};
