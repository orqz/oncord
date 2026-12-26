// SPDX-License-Identifier: GPL-3.0-or-later
// UnlockedAvatarZoom: the avatar crop window's zoom range.

// UAZ_SLIDER    loads "IMAGE_UPLOAD_SCALE_A11Y_LABEL" and the step, 0.05 (0x3ccccccd). The range is
//               one 64-bit immediate, minimum 1.0 in the low half, maximum 2.0 in the high half:
//               x86-64 `movabs rax, 0x400000003f800000`, arm64 `mov x8, #0x3f800000; movk x8,
//               #0x4000, lsl #48`. The maximum becomes 4.0 (0x40800000).
// UAZ_SET_ZOOM  the picture's own state limits the zoom again, min(max(zoom, 1.0), 2.0). arm64
//               `fmov s1, #2.0`; x86-64 loads a constant the whole program shares, so the load is
//               pointed at another one, 4.0 (UAZ_FOUR).

// The cut-out is worked out from that same state, with no limit of its own.

enum { UAZ_SLIDER, UAZ_SET_ZOOM, UAZ_NFN };
enum { UAZ_NDATA, UAZ_FOUR = UAZ_NDATA };   // not on macOS: the number is in the instruction

static const struct native_build UAZ_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [UAZ_SLIDER] = {0x120daeec, 0x237, 0x729fad1543a2c434},    // the whole function ("IMAGE_UPLOAD_SCALE_A11Y_LABEL" lea at 0x120daff2)
        [UAZ_SET_ZOOM] = {0x190af3b1, 0x107, 0x763533159b824fc7},  // the whole function, called at 0x121b5187
     },
     .data = {
        [UAZ_FOUR] = {0x193f8d8, 0x4, 0x4b72b67f9c5cec35},   // 4.0 (rodata)
     },
     .patch = {
        {0x120daf2f, FROM(0x00, 0x00, 0x00, 0x40), TO(0x00, 0x00, 0x80, 0x40)},   // movabs rax at 0x120daf29: high half 2.0 -> 4.0
        {0x190af3c1, FROM(0x23, 0xe3, 0x88, 0xe8), TO(0x13, 0x05, 0x89, 0xe8)},   // movss xmm4, [2.0] at 0x190af3bd -> [4.0]
     }},
    {"2.0.102170",
     .fn = {
        [UAZ_SLIDER] = {0x120db22c, 0x237, 0x51b034712dae8a4a},
        [UAZ_SET_ZOOM] = {0x190af8d1, 0x107, 0x0a0a29305755bc67},
     },
     .data = {
        [UAZ_FOUR] = {0x193f9e8, 0x4, 0x4b72b67f9c5cec35},   // 4.0 (rodata)
     },
     .patch = {
        {0x120db26f, FROM(0x00, 0x00, 0x00, 0x40), TO(0x00, 0x00, 0x80, 0x40)},
        {0x190af8e1, FROM(0x13, 0xdf, 0x88, 0xe8), TO(0x03, 0x01, 0x89, 0xe8)},
     }},
    {"2.0.102204",
     .fn = {
        [UAZ_SLIDER] = {0x120e156c, 0x237, 0x623e6dc99686b590},
        [UAZ_SET_ZOOM] = {0x190b8e11, 0x107, 0x75d11e8ed3ed4ad5},
     },
     .data = {
        [UAZ_FOUR] = {0x19402b0, 0x4, 0x4b72b67f9c5cec35},   // 4.0 (rodata)
     },
     .patch = {
        {0x120e15af, FROM(0x00, 0x00, 0x00, 0x40), TO(0x00, 0x00, 0x80, 0x40)},
        {0x190b8e21, FROM(0x9b, 0x52, 0x88, 0xe8), TO(0x8b, 0x74, 0x88, 0xe8)},
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [UAZ_SLIDER] = {0x911fc19, 0x1e7, 0xafbdb127186994c5},     // the whole function (label lea at 0x911fd01)
        [UAZ_SET_ZOOM] = {0xf3abc7b, 0x121, 0x4381073806695dbe},   // the whole function, called at 0x91b79c4
     },
     .data = {
        [UAZ_FOUR] = {0x1410d6e0, 0x4, 0x4b72b67f9c5cec35},   // 4.0 (.rdata)
     },
     .patch = {
        {0x911fc6c, FROM(0x00, 0x00, 0x00, 0x40), TO(0x00, 0x00, 0x80, 0x40)},    // movabs rax at 0x911fc66: high half 2.0 -> 4.0
        {0xf3abc98, FROM(0xe4, 0x44, 0xd6, 0x04), TO(0x44, 0x1a, 0xd6, 0x04)},    // movss xmm4, [2.0] at 0xf3abc94 -> [4.0]
     }},
    {"2.0.102170",
     .fn = {
        [UAZ_SLIDER] = {0x911fc19, 0x1e7, 0x838d0b4aef98cbd5},
        [UAZ_SET_ZOOM] = {0xf3beacb, 0x121, 0x0bf8692a5ee52ac1},
     },
     .data = {
        [UAZ_FOUR] = {0x141126f0, 0x4, 0x4b72b67f9c5cec35},   // 4.0 (.rdata)
     },
     .patch = {
        {0x911fc6c, FROM(0x00, 0x00, 0x00, 0x40), TO(0x00, 0x00, 0x80, 0x40)},
        {0xf3beae8, FROM(0xa4, 0x66, 0xd5, 0x04), TO(0x04, 0x3c, 0xd5, 0x04)},
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [UAZ_SLIDER] = {0x10739e004, 0x230, 0x67d9819d5b8573b7},   // the whole function (label ref at 0x10739e0c4)
        [UAZ_SET_ZOOM] = {0x10d30f190, 0xb0, 0xf000d1636a676e0f},  // the whole function, called at 0x1073f9f80
     },
     .patch = {
        {0x10739e048, FROM(A64(0xf2e80008)), TO(A64(0xf2e81008))},   // movk x8, #0x4000, lsl #48 -> #0x4080: 2.0 -> 4.0
        {0x10d30f19c, FROM(A64(0x1e201001)), TO(A64(0x1e221001))},   // fmov s1, #2.0 -> #4.0
     }},
    {"2.0.102170",
     .fn = {
        [UAZ_SLIDER] = {0x10739e004, 0x230, 0xebd3f59cf641f46f},
        [UAZ_SET_ZOOM] = {0x10d30fbd0, 0xb0, 0xf000d1636a676e0f},
     },
     .patch = {
        {0x10739e048, FROM(A64(0xf2e80008)), TO(A64(0xf2e81008))},   // movk x8, #0x4000, lsl #48 -> #0x4080: 2.0 -> 4.0
        {0x10d30fbdc, FROM(A64(0x1e201001)), TO(A64(0x1e221001))},   // fmov s1, #2.0 -> #4.0
     }},
#endif
    {0},
};
