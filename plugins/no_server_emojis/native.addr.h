// SPDX-License-Identifier: GPL-3.0-or-later
// NoServerEmojis: the step that turns the ':' search's matches into suggestions.

// NSE_COLLECT  collect(out, &iter) -> out (macOS: out in x8, iter in x0), an in-place collect of a
//              vec::IntoIter {buf +0, ptr +8, cap +0x10, end +0x18} of matches, 0x130 bytes each.
//              Its only caller is the composer's autocomplete builder
//              (composer_autocomplete_query.rs, the function comparing the typed character with
//              '#', ':' and '@').
// NSE_CONVERT  the converter it runs. A match's first word is 0 for a Unicode emoji, else a custom
//              one with its id at +8 and its server's name, a String, at
//              +0x40.

enum { NSE_COLLECT, NSE_CONVERT, NSE_NFN };
enum { NSE_NDATA };

#define NSE_STRIDE 0x130   // one match
#define NSE_SERVER 0x40    // in it: the server's name {capacity, address, length}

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
    {"2.0.102170",
     .fn = {
        [NSE_COLLECT] = {0x10df113c, 0x40, 0x108bdb11d8ce40bc},
        [NSE_CONVERT] = {0x10e2aeda, 0x40, 0xb10968e97a0b09c1},    // checked only: what the first word means
     },
     .start = {
        [NSE_COLLECT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53,
                              0x48, 0x81, 0xec, 0x88, 0x02, 0x00, 0x00),   // push x6; sub rsp, 0x288
     }},
    {"2.0.102204",
     .fn = {
        [NSE_COLLECT] = {0x10df747c, 0x40, 0x108bdb11d8ce40bc},
        [NSE_CONVERT] = {0x10e3121a, 0x40, 0x5309e8b35acf0b4c},    // checked only: what the first word means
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
    {"2.0.102170",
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
    {"2.0.102170",
     .fn = {
        [NSE_COLLECT] = {0x1061ba928, 0x40, 0x858d57c4f6b91e68},
        [NSE_CONVERT] = {0x1061d0904, 0x40, 0xc738b2d4e2ff6247},   // checked only
     },
     .start = {
        [NSE_COLLECT] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x4
     }},
#endif
    {0},
};
