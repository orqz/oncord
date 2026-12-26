// SPDX-License-Identifier: GPL-3.0-or-later
// MoreQuickReactions: where Phoenix keeps the hover bar to three quick reactions.

// MQR_BAR takes the frecent emojis (0x78 bytes each), tops the list up from three defaults (a
// static table, "sparkling_heart" last), then collects through a take whose n is stored right
// before:
//     x86-64: mov qword ptr [reg + 0x20], 3   (REX.W C7 /0 disp8 imm32)
//     arm64:  mov w8, #3; stur x8, [x29, #-0x40]
// Linux and Windows: a callee of a function with a panic Location in chat/modal.rs; macOS: the
// function that loads the defaults table.

// TO holds the default (5); mqr_install writes the setting's count itself.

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
    {"2.0.102170",
     .fn = {
        [MQR_BAR] = {0x182ce4d8, 0x1ed, 0x97eac6b3a888949e},   // the whole function
     },
     .patch = {
        {0x182ce663, FROM(0x48, 0xc7, 0x46, 0x20, 0x03, 0x00, 0x00, 0x00), TO(0x48, 0xc7, 0x46, 0x20, 0x05, 0x00, 0x00, 0x00)},   // mov qword ptr [rsi + 0x20], 3
     }},
    {"2.0.102204",
     .fn = {
        [MQR_BAR] = {0x182d7b18, 0x1ed, 0x1bc3287ca4d568fb},   // the whole function
     },
     .patch = {
        {0x182d7ca3, FROM(0x48, 0xc7, 0x46, 0x20, 0x03, 0x00, 0x00, 0x00), TO(0x48, 0xc7, 0x46, 0x20, 0x05, 0x00, 0x00, 0x00)},   // mov qword ptr [rsi + 0x20], 3
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [MQR_BAR] = {0xe87f2bb, 0x1b7, 0xee0b62eda374eb25},    // the whole function
     },
     .patch = {
        {0xe87f449, FROM(0x48, 0xc7, 0x42, 0x20, 0x03, 0x00, 0x00, 0x00), TO(0x48, 0xc7, 0x42, 0x20, 0x05, 0x00, 0x00, 0x00)},   // mov qword ptr [rdx + 0x20], 3
     }},
    {"2.0.102170",
     .fn = {
        [MQR_BAR] = {0xe89ff0b, 0x1b7, 0x0a974cd5dcee8ab6},    // the whole function
     },
     .patch = {
        {0xe8a0099, FROM(0x48, 0xc7, 0x42, 0x20, 0x03, 0x00, 0x00, 0x00), TO(0x48, 0xc7, 0x42, 0x20, 0x05, 0x00, 0x00, 0x00)},   // mov qword ptr [rdx + 0x20], 3
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [MQR_BAR] = {0x10c6d8668, 0x198, 0x527b9dc13259a77c},  // the whole function
     },
     .patch = {
        {0x10c6d879c, FROM(A64(0x52800068)), TO(A64(0x528000a8))},   // mov w8, #3
     }},
    {"2.0.102170",
     .fn = {
        [MQR_BAR] = {0x10c6d90a8, 0x198, 0x37b9a775b62d1f35},  // the whole function
     },
     .patch = {
        {0x10c6d91dc, FROM(A64(0x52800068)), TO(A64(0x528000a8))},   // mov w8, #3
     }},
#endif
    {0},
};
