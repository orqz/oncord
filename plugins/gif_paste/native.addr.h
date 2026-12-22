// SPDX-License-Identifier: GPL-3.0-or-later

enum { GP_SEND, GP_UPDATE, GP_INSERT, GP_DROP_GIF, GP_DROP_TEXT, GP_NFN };
enum { GP_NAME, GP_NDATA };

#if NATIVE_LINUX
#define COMPOSER_EDITOR 0x1a90
#define COMPOSER_VTABLE 0x1ad636e8
#elif NATIVE_WINDOWS
#define COMPOSER_EDITOR 0x1aa8
#define COMPOSER_VTABLE 0x14914df0
#elif NATIVE_MAC
#define COMPOSER_EDITOR 0x1a80
#define COMPOSER_VTABLE 0x119f6b090
#else
#define COMPOSER_EDITOR 0
#define COMPOSER_VTABLE 0
#endif

static const struct native_build GP_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [GP_SEND]   = {0xea3f0d9,  0x40, 0x685e6cf710be3980},
        [GP_UPDATE] = {0x16698000, 0x40, 0xafb5391bc6db0a93},
        [GP_INSERT] = {0xe84597f,  0xcb, 0xd9df831bae34fd11},   // whole
        [GP_DROP_GIF]  = {0xe6a6910, 0x68, 0x8debd5e26a28685c},   // whole
        [GP_DROP_TEXT] = {0xe669861, 0x37, 0x284d53a7b67899f1},   // whole
     },
     .start = {
        [GP_SEND] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x03, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x3d8
     },
     .data = {
        [GP_NAME] = {0x1980d22, 0x36, 0x7567670630a6b87b},
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [GP_SEND]   = {0x615fa86, 0x40, 0x48af030fe8e3f844},
        [GP_UPDATE] = {0xb927da0, 0x40, 0x101f433678753118},
        [GP_INSERT] = {0x5fc2ed0, 0xba, 0x802a62d3fd9b382d},    // whole
        [GP_DROP_GIF]  = {0x2e75d82, 0x47, 0xc60aca529dbf1145},   // whole
        [GP_DROP_TEXT] = {0x1160,    0x2a, 0x725f98dbffc4a344},   // whole
     },
     .start = {
        [GP_SEND] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x04, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; sub rsp, 0x408
     },
     .data = {
        [GP_NAME] = {0x148ff55b, 0x36, 0x7567670630a6b87b},
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [GP_SEND]   = {0x103c8522c, 0x40,  0x6d08b88bf326a0a9},
        [GP_UPDATE] = {0x10a9e7b14, 0x40,  0xf4bdfa98f210468a},
        [GP_INSERT] = {0x103b71aac, 0x100, 0x46ddf2853fe49231},  // whole
        [GP_DROP_GIF]  = {0x103aab300, 0x84, 0xc9ce80df73672e4e}, // whole
        [GP_DROP_TEXT] = {0x103a7bdb8, 0x3c, 0x2991fe64fb5fabaf}, // whole
     },
     .start = {
        [GP_SEND] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25, [sp, #0x10]; stp x24, x23, [sp, #0x20]; stp x22, x21, [sp, #0x30]
     },
     .data = {
        [GP_NAME] = {0x110cc2696, 0x36, 0x7567670630a6b87b},
     }},
#endif
    {0},
};
