// SPDX-License-Identifier: GPL-3.0-or-later
// BetterRoleDot: the coloured dot of a role in a profile.

// BRD_DOT  dot(out, id, 1, 0xRRGGBB, &server, &faint colour, app) -> AnyElement (macOS: out in x8).
//          A short function that hands on to the dot of the role settings' look, or an empty Div. Its
//          only caller is the one that builds the pills ("pb-role-{}-{}-{}").
enum { BRD_DOT, BRD_NFN };
enum { BRD_NDATA };

#define BRD_NO_COLOUR 0xc4c9ceu   // what the caller hands over for a role without one

static const struct native_build BRD_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [BRD_DOT] = {0xbb1ce09, 0xf3, 0xa31f4e9fb79b448e},   // the whole function
     },
     .start = {
        [BRD_DOT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53,
                          0x48, 0x81, 0xec, 0xb8, 0x00, 0x00, 0x00),   // push x6; sub rsp, 0xb8
     }},
    {"2.0.102170",
     .fn = {
        [BRD_DOT] = {0xbb1d149, 0xf3, 0xc1a8e6eebd8f2622},   // the whole function
     },
     .start = {
        [BRD_DOT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53,
                          0x48, 0x81, 0xec, 0xb8, 0x00, 0x00, 0x00),   // push x6; sub rsp, 0xb8
     }},
    {"2.0.102204",
     .fn = {
        [BRD_DOT] = {0xbb1f109, 0xf3, 0xbec376034902fb94},   // the whole function
     },
     .start = {
        [BRD_DOT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53,
                          0x48, 0x81, 0xec, 0xb8, 0x00, 0x00, 0x00),   // push x6; sub rsp, 0xb8
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [BRD_DOT] = {0x138f906, 0x101, 0xd0d7b7d80254c2d3},  // the whole function
     },
     .start = {
        [BRD_DOT] = START(0x55, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x01, 0x00, 0x00,
                          0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push x4; sub rsp, 0x108; lea rbp, [rsp + 0x80]
     }},
    {"2.0.102170",
     .fn = {
        [BRD_DOT] = {0x138f906, 0x101, 0x4a5a9b7cd70d6e48},  // the whole function
     },
     .start = {
        [BRD_DOT] = START(0x55, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x01, 0x00, 0x00,
                          0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push x4; sub rsp, 0x108; lea rbp, [rsp + 0x80]
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [BRD_DOT] = {0x100e398d0, 0x110, 0xa81f8d24e09d65a4},   // the whole function
     },
     .start = {
        [BRD_DOT] = START(A64(0xd10403ff), A64(0xa90b67fa), A64(0xa90c5ff8), A64(0xa90d57f6)),   // sub sp, sp, #0x100; stp x3
     }},
    {"2.0.102170",
     .fn = {
        [BRD_DOT] = {0x100e398d0, 0x110, 0xbb1349d97f3ca14e},   // the whole function
     },
     .start = {
        [BRD_DOT] = START(A64(0xd10403ff), A64(0xa90b67fa), A64(0xa90c5ff8), A64(0xa90d57f6)),   // sub sp, sp, #0x100; stp x3
     }},
#endif
    {0},
};
