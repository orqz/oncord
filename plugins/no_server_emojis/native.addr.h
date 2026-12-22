// SPDX-License-Identifier: GPL-3.0-or-later

enum { NSE_COLLECT, NSE_CONVERT, NSE_NFN };
enum { NSE_NDATA };

#define NSE_STRIDE 0x130   // one match

static const struct native_build NSE_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [NSE_COLLECT] = {0x10df0dfc, 0x40, 0x108bdb11d8ce40bc},
        [NSE_CONVERT] = {0x10e2ab9a, 0x40, 0xc10aaa086359a88b},    // checked only: what the first word means
     },
     .start = {
        [NSE_COLLECT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53,
                              0x48, 0x81, 0xec, 0x88, 0x02, 0x00, 0x00),   // push x6; sub rsp, 0x288
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [NSE_COLLECT] = {0x7b41005, 0x40, 0x2d601e52652346d8},
        [NSE_CONVERT] = {0x7b5a6c0, 0x40, 0x07f1d14cdabb628f},     // checked only
     },
     .start = {
        [NSE_COLLECT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53,
                              0x48, 0x81, 0xec, 0xa8, 0x02, 0x00, 0x00),   // push x8; sub rsp, 0x2a8
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [NSE_COLLECT] = {0x1061ba928, 0x40, 0x858d57c4f6b91e68},
        [NSE_CONVERT] = {0x1061d0904, 0x40, 0x0cc4b290e26c299d},   // checked only
     },
     .start = {
        [NSE_COLLECT] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x4
     }},
#endif
    {0},
};
