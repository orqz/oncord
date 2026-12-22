// SPDX-License-Identifier: GPL-3.0-or-later

enum { MQR_BAR, MQR_NFN };
enum { MQR_NDATA };

static const struct native_build MQR_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [MQR_BAR] = {0x182cdfb8, 0x1ed, 0x693b962eb180f1a5},   // the whole function
     },
     .patch = {
        {0x182ce143, FROM(0x48, 0xc7, 0x46, 0x20, 0x03, 0x00, 0x00, 0x00), TO(0x48, 0xc7, 0x46, 0x20, 0x05, 0x00, 0x00, 0x00)},   // mov qword ptr [rsi + 0x20], 3
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [MQR_BAR] = {0xe87f2bb, 0x1b7, 0xee0b62eda374eb25},    // the whole function
     },
     .patch = {
        {0xe87f449, FROM(0x48, 0xc7, 0x42, 0x20, 0x03, 0x00, 0x00, 0x00), TO(0x48, 0xc7, 0x42, 0x20, 0x05, 0x00, 0x00, 0x00)},   // mov qword ptr [rdx + 0x20], 3
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [MQR_BAR] = {0x10c6d8668, 0x198, 0x527b9dc13259a77c},  // the whole function
     },
     .patch = {
        {0x10c6d879c, FROM(A64(0x52800068)), TO(A64(0x528000a8))},   // mov w8, #3
     }},
#endif
    {0},
};
