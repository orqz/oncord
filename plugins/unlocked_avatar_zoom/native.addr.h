// SPDX-License-Identifier: GPL-3.0-or-later

enum { UAZ_SLIDER, UAZ_NFN };
enum { UAZ_NDATA };

static const struct native_build UAZ_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [UAZ_SLIDER] = {0x120daeec, 0x237, 0x729fad1543a2c434},    // the whole function ("IMAGE_UPLOAD_SCALE_A11Y_LABEL" lea at 0x120daff2)
     },
     .patch = {
        {0x120daf2f, FROM(0x00, 0x00, 0x00, 0x40), TO(0x00, 0x00, 0x80, 0x40)},   // movabs rax at 0x120daf29: high half 2.0 -> 4.0
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [UAZ_SLIDER] = {0x911fc19, 0x1e7, 0xafbdb127186994c5},     // the whole function (label lea at 0x911fd01)
     },
     .patch = {
        {0x911fc6c, FROM(0x00, 0x00, 0x00, 0x40), TO(0x00, 0x00, 0x80, 0x40)},    // movabs rax at 0x911fc66: high half 2.0 -> 4.0
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [UAZ_SLIDER] = {0x10739e004, 0x230, 0x67d9819d5b8573b7},   // the whole function (label ref at 0x10739e0c4)
     },
     .patch = {
        {0x10739e048, FROM(A64(0xf2e80008)), TO(A64(0xf2e81008))},   // movk x8, #0x4000, lsl #48 -> #0x4080: 2.0 -> 4.0
     }},
#endif
    {0},
};
