// SPDX-License-Identifier: GPL-3.0-or-later
// FavoriteEmojiFirst: the search behind the ":" suggestions.

// FEF_SEARCH, search(out, state, place, text, text_len, limit, emoticon, flag) -> out (macOS: out in
//            x8): the emojis matching what follows the ":", best first, at most `limit` (0: all).
//            out = {cap, ptr, len} of FEF_ROW bytes each. Found from "queryResults", which only the
//            suggestions' loader has: the last call there builds the list, and the one after its
//            "limit is 50, or 10 with stickers" makes this call. It reads state + 0x3af0.
// FEF_DROP   drop(rows, n): frees rows. The same caller cuts its list with it.

enum { FEF_SEARCH, FEF_DROP, FEF_NFN };
enum { FEF_NDATA };

static const struct native_build FEF_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [FEF_SEARCH] = {0x182bf8e6, 0x40, 0x4e3f76b941600eb7},
        [FEF_DROP]   = {0x18297335, 0x40, 0xaf3239f062db988d},
     },
     .start = {
        [FEF_SEARCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x68),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x68
     }},
    {"2.0.102170",
     .fn = {
        [FEF_SEARCH] = {0x182bfe06, 0x40, 0x07c570bea95bdc17},
        [FEF_DROP]   = {0x18297855, 0x40, 0xaf3239f062db988d},
     },
     .start = {
        [FEF_SEARCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x68),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x68
     }},
    {"2.0.102204",
     .fn = {
        [FEF_SEARCH] = {0x182c9446, 0x40, 0x90b2fb1a93f46c7f},
        [FEF_DROP]   = {0x182a0e95, 0x40, 0xaf3239f062db988d},
     },
     .start = {
        [FEF_SEARCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x68),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x68
     }},
    {"2.0.102217",
     .fn = {
        [FEF_SEARCH] = {0x18fcb7a3, 0x40, 0x144e198c980d4069},
        [FEF_DROP]   = {0x18fa14ba, 0x40, 0xaf3239f062db988d},
     },
     .start = {
        [FEF_SEARCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x68),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x68
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [FEF_SEARCH] = {0xfbc0cbb, 0x40, 0xa179b1472d9f316e},
        [FEF_DROP]   = {0xe872622, 0x40, 0x82a4589fc5dff067},
     },
     .start = {
        [FEF_SEARCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xc8
     }},
    {"2.0.102170",
     .fn = {
        [FEF_SEARCH] = {0xfbd41cb, 0x40, 0xa179b1472d9f316e},
        [FEF_DROP]   = {0xe893272, 0x40, 0xd534c5521930c514},
     },
     .start = {
        [FEF_SEARCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xc8
     }},
    {"2.0.102217",
     .fn = {
        [FEF_SEARCH] = {0x12be04e4, 0x40, 0xa179b1472d9f316e},
        [FEF_DROP]   = {0xf0cf730, 0x40, 0x5a9b89282d910cb7},
     },
     .start = {
        [FEF_SEARCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xc8
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [FEF_SEARCH] = {0x10c6ab8fc, 0x40, 0x7fe7f60374c43962},
        [FEF_DROP]   = {0x10c6c9808, 0x40, 0x97f4beae1d15c21c},
     },
     .start = {
        [FEF_SEARCH] = START(A64(0xd10343ff), A64(0xa9076ffc), A64(0xa90867fa), A64(0xa9095ff8)),   // sub sp, sp, #0xd0; stp x28, x27 / x26, x25 / x24, x23
     }},
    {"2.0.102170",
     .fn = {
        [FEF_SEARCH] = {0x10c6ac33c, 0x40, 0x7fe7f60374c43962},
        [FEF_DROP]   = {0x10c6ca248, 0x40, 0x97f4beae1d15c21c},
     },
     .start = {
        [FEF_SEARCH] = START(A64(0xd10343ff), A64(0xa9076ffc), A64(0xa90867fa), A64(0xa9095ff8)),   // sub sp, sp, #0xd0; stp x28, x27 / x26, x25 / x24, x23
     }},
    {"2.0.102217",
     .fn = {
        [FEF_SEARCH] = {0x10cfabd00, 0x40, 0x7fe7f60374c43962},
        [FEF_DROP]   = {0x10cf732e0, 0x40, 0x412118e130af9544},
     },
     .start = {
        [FEF_SEARCH] = START(A64(0xd10343ff), A64(0xa9076ffc), A64(0xa90867fa), A64(0xa9095ff8)),   // sub sp, sp, #0xd0; stp x28, x27 / x26, x25 / x24, x23
     }},
#endif
    {0},
};
