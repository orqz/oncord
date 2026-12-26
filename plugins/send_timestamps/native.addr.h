// SPDX-License-Identifier: GPL-3.0-or-later
// SendTimestamps: chat_bar.h's rows, then composer.h's (quick_mention/native.addr.h says what they are)
#include "../../preload/native/chat_bar.h"
#include "../../preload/native/chat_pane.h"

enum { ST_UPGRADE = CB_NFN, ST_DROP, ST_UPDATE, ST_INSERT, ST_NFN };
enum { ST_PANE_TYPE, ST_PANE_NAME, ST_EDITOR_NAME, ST_VTABLE, ST_EDITOR, ST_NDATA };

static const struct native_build ST_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [CB_PART]     = {0xc313d9f,  0x40, 0x5b8fb34db73d6f11},
        [CB_NEW]      = {0x12bf59a1, 0x40, 0x0960ed21ec378efb},
        [CB_INTO_ANY] = {0x15152ea0, 0x40, 0x1a6e2a67879e991b},
        [CB_TIP]      = {0x14bc4b00, 0x40, 0x9c379ff2f49afe3e},
        [CB_FOCUS]    = {0x166f4600, 0x40, 0xf1528e2f06c92ace},
        [CB_BOUNDS]   = {0x16710966, 0x11, 0xcf78b0b8b3963f8a},   // movups [r12 + 0x2c08], xmm0; mov [r12 + 0x2c18], r10
        [ST_UPGRADE] = {0x166b77d0, 0x40, 0x0500c022c534faaf},
        [ST_DROP] = {0xe6abae0,  0x40, 0x90c3cb56fcc16e44},
        [ST_UPDATE] = {0x16698000, 0x40, 0xafb5391bc6db0a93},
        [ST_INSERT] = {0xe84597f,  0xcb, 0xd9df831bae34fd11},   // whole
     },
     .start = {
        [CB_PART]     = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x38, 0x0c, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xc38
     },
     .data = {
        [ST_PANE_TYPE] = {0x174df70, 0x10, 0xbbc09f99db8c3f2a},   // TypeId of ChatPaneView
        [ST_PANE_NAME] = {0x1a5fbf1, 0x2e, 0x18f3c9b05e448d8e},   // "discord_desktop_chat::chat::pane::ChatPaneView"
        [ST_EDITOR_NAME] = {0x1980d22, 0x36, 0x7567670630a6b87b},
        [ST_VTABLE] = {0x1ad636e8, 0x18, 0xf1ce125072bc1815},   // {no drop, 0x18, 8}
        [ST_EDITOR] = {0xea3f10a, 0x7, 0x1a373e12caf1bef9},   // lea rsi, [rdi + 0x1a90], in GifPaste's GP_SEND
     }},
    {"2.0.102170",
     .fn = {
        [CB_PART]     = {0xc3140df,  0x40, 0x1e7896632313156c},
        [CB_NEW]      = {0x12bf5ce1, 0x40, 0x0960ed21ec378efb},
        [CB_INTO_ANY] = {0x151531e0, 0x40, 0x6e7e214795936ba1},
        [CB_TIP]      = {0x14bc4e40, 0x40, 0x0a316ed3965e8af6},
        [CB_FOCUS]    = {0x166f4940, 0x40, 0xf1528e2f06c92ace},
        [CB_BOUNDS]   = {0x16710ca6, 0x11, 0xcf78b0b8b3963f8a},   // movups [r12 + 0x2c08], xmm0; mov [r12 + 0x2c18], r10
        [ST_UPGRADE] = {0x166b7b10, 0x40, 0x0500c022c534faaf},
        [ST_DROP] = {0xe6abe20,  0x40, 0xde7564da38a21622},
        [ST_UPDATE] = {0x16698340, 0x40, 0xafb5391bc6db0a93},
        [ST_INSERT] = {0xe845cbf,  0xcb, 0xb1f215dd76276ada},   // whole
     },
     .start = {
        [CB_PART]     = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x38, 0x0c, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xc38
     },
     .data = {
        [ST_PANE_TYPE] = {0x174e070, 0x10, 0xbbc09f99db8c3f2a},   // TypeId of ChatPaneView
        [ST_PANE_NAME] = {0x1a5fd11, 0x2e, 0x18f3c9b05e448d8e},   // "discord_desktop_chat::chat::pane::ChatPaneView"
        [ST_EDITOR_NAME] = {0x1980e42, 0x36, 0x7567670630a6b87b},
        [ST_VTABLE] = {0x1ad63be8, 0x18, 0xf1ce125072bc1815},   // {no drop, 0x18, 8}
        [ST_EDITOR] = {0xea3f44a, 0x7, 0x1a373e12caf1bef9},   // lea rsi, [rdi + 0x1a90], in GifPaste's GP_SEND
     }},
    {"2.0.102204",
     .fn = {
        [CB_PART]     = {0xc31609f,  0x40, 0xbe4c60b1dbab8bf1},
        [CB_NEW]      = {0x12bfc021, 0x40, 0x0960ed21ec378efb},
        [CB_INTO_ANY] = {0x1515c830, 0x40, 0xb04c4cade360f089},
        [CB_TIP]      = {0x14bce490, 0x40, 0x3ebeea8d2e2a7f07},
        [CB_FOCUS]    = {0x166fdf80, 0x40, 0xf1528e2f06c92ace},
        [CB_BOUNDS]   = {0x1671a2e6, 0x11, 0xcf78b0b8b3963f8a},   // movups [r12 + 0x2c08], xmm0; mov [r12 + 0x2c18], r10
        [ST_UPGRADE] = {0x166c1150, 0x40, 0x0500c022c534faaf},
        [ST_DROP] = {0xe6adde0,  0x40, 0x66bdc7ddfe893870},
        [ST_UPDATE] = {0x166a1980, 0x40, 0xafb5391bc6db0a93},
        [ST_INSERT] = {0xe847c7f,  0xcb, 0xd683854e7d2e131e},   // whole
     },
     .start = {
        [CB_PART]     = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x38, 0x0c, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xc38
     },
     .data = {
        [ST_PANE_TYPE] = {0x174e870, 0x10, 0xbbc09f99db8c3f2a},   // TypeId of ChatPaneView
        [ST_PANE_NAME] = {0x1a605f1, 0x2e, 0x18f3c9b05e448d8e},   // "discord_desktop_chat::chat::pane::ChatPaneView"
        [ST_EDITOR_NAME] = {0x1981722, 0x36, 0x7567670630a6b87b},
        [ST_VTABLE] = {0x1ad6c728, 0x18, 0xf1ce125072bc1815},   // {no drop, 0x18, 8}
        [ST_EDITOR] = {0xea4140a, 0x7, 0x1a373e12caf1bef9},   // lea rsi, [rdi + 0x1a90], in GifPaste's GP_SEND
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [CB_PART]     = {0x1889820, 0x40, 0xa88c32343bcacf0c},
        [CB_NEW]      = {0xe08253a, 0x40, 0xd6e689b3d4969a9f},
        [CB_INTO_ANY] = {0xb060660, 0x40, 0x1478f0b5d45ba9b4},
        [CB_TIP]      = {0xa5a29a0, 0x40, 0x0b0b9b3a92985010},
        [CB_FOCUS]    = {0xb974fb0, 0x40, 0xb59a3dcf3d7923a2},
        [CB_BOUNDS]   = {0xb9901b2, 0xf, 0x80f3ac0d22b99f94},   // movups [r13 + 0x2c08], xmm0; mov [r13 + 0x2c18], rsi
        [ST_UPGRADE] = {0xb92fe40,  0x40, 0xb20e81a79f759797},
        [ST_DROP] = {0x773b,     0x40, 0x6e9cfa65916683aa},
        [ST_UPDATE] = {0xb927da0,  0x40, 0x101f433678753118},
        [ST_INSERT] = {0x5fc2ed0,  0xba, 0x802a62d3fd9b382d},   // whole
     },
     .start = {
        [CB_PART]     = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x0c, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xcb8
     },
     .data = {
        [ST_PANE_TYPE] = {0x14368b60, 0x10, 0xbbc09f99db8c3f2a},  // TypeId of ChatPaneView
        [ST_PANE_NAME] = {0x148ff3a8, 0x2e, 0x18f3c9b05e448d8e},
        [ST_EDITOR_NAME] = {0x148ff55b, 0x36, 0x7567670630a6b87b},
        [ST_VTABLE] = {0x14914df0, 0x18, 0xf1ce125072bc1815},   // {no drop, 0x18, 8}
        [ST_EDITOR] = {0x615face, 0x7, 0x23b66ef999b75df7},   // lea rdx, [rcx + 0x1aa8], in GifPaste's GP_SEND
     }},
    {"2.0.102170",
     .fn = {
        [CB_PART]     = {0x1889820, 0x40, 0xa88c32343bcacf0c},
        [CB_NEW]      = {0xe0a325a, 0x40, 0xd6e689b3d4969a9f},
        [CB_INTO_ANY] = {0xb060660, 0x40, 0xae87d15aa708cec3},
        [CB_TIP]      = {0xa5a29a0, 0x40, 0x3248f00c1b28a1b7},
        [CB_FOCUS]    = {0xb974fb0, 0x40, 0xb59a3dcf3d7923a2},
        [CB_BOUNDS]   = {0xb9901b2, 0xf, 0x80f3ac0d22b99f94},   // movups [r13 + 0x2c08], xmm0; mov [r13 + 0x2c18], rsi
        [ST_UPGRADE] = {0xb92fe40,  0x40, 0xb20e81a79f759797},
        [ST_DROP] = {0x773b,     0x40, 0x6e9cfa65916683aa},
        [ST_UPDATE] = {0xb927da0,  0x40, 0x101f433678753118},
        [ST_INSERT] = {0x5fc2ed0,  0xba, 0x94391be3d8658a8a},   // whole
     },
     .start = {
        [CB_PART]     = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x0c, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xcb8
     },
     .data = {
        [ST_PANE_TYPE] = {0x1436db70, 0x10, 0xbbc09f99db8c3f2a},  // TypeId of ChatPaneView
        [ST_PANE_NAME] = {0x149043b8, 0x2e, 0x18f3c9b05e448d8e},
        [ST_EDITOR_NAME] = {0x1490456b, 0x36, 0x7567670630a6b87b},
        [ST_VTABLE] = {0x14919e00, 0x18, 0xf1ce125072bc1815},   // {no drop, 0x18, 8}
        [ST_EDITOR] = {0x615face, 0x7, 0x23b66ef999b75df7},   // lea rdx, [rcx + 0x1aa8], in GifPaste's GP_SEND
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [CB_PART]     = {0x101260ca8, 0x40, 0xbf82d1c538628859},   // these four: out in x8
        [CB_NEW]      = {0x10811ddb4, 0x40, 0x12c44c177c913188},
        [CB_INTO_ANY] = {0x109d5f088, 0x40, 0x91b9e2c36ce6af69},
        [CB_TIP]      = {0x109730994, 0x40, 0x9b1048dea93d2f58},
        [CB_FOCUS]    = {0x10aa1305c, 0x40, 0x7d875ab426070033},
        [CB_BOUNDS]   = {0x10aa1d010, 0xc, 0x28715139d7364f73},   // mov w12, #0x2c08; str q0, [x20, x12]; str x15, [x20, #0x2c18]
        [ST_UPGRADE] = {0x10ab54cc8, 0x40,  0x39f66bb9ec318c7c},   // returns through x8
        [ST_DROP] = {0x103aafec4, 0x40,  0x39a6555d8c6e57e9},
        [ST_UPDATE] = {0x10a9e7b14, 0x40,  0xf4bdfa98f210468a},
        [ST_INSERT] = {0x103b71aac, 0x100, 0x46ddf2853fe49231},   // whole
     },
     .start = {
        [CB_PART]     = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
     },
     .data = {
        [ST_PANE_TYPE] = {0x110cb4190, 0x10, 0xbbc09f99db8c3f2a}, // TypeId of ChatPaneView
        [ST_PANE_NAME] = {0x110cc250d, 0x2e, 0x18f3c9b05e448d8e},
        [ST_EDITOR_NAME] = {0x110cc2696, 0x36, 0x7567670630a6b87b},
        [ST_VTABLE] = {0x119f6b090, 0x18, 0xf1ce125072bc1815},   // {no drop, 0x18, 8}
        [ST_EDITOR] = {0x103c85270, 0x4, 0x99ba7ac0c8704f60},   // mov w8, #0x1a80, in GifPaste's GP_SEND
     }},
    {"2.0.102170",
     .fn = {
        [CB_PART]     = {0x101260ca8, 0x40, 0xbf82d1c538628859},   // these four: out in x8
        [CB_NEW]      = {0x10811ddd8, 0x40, 0x12c44c177c913188},
        [CB_INTO_ANY] = {0x109d5f088, 0x40, 0x106e019046fa9ba3},
        [CB_TIP]      = {0x109730994, 0x40, 0x9b1048dea93d2f58},
        [CB_FOCUS]    = {0x10aa1305c, 0x40, 0x7d875ab426070033},
        [CB_BOUNDS]   = {0x10aa1d010, 0xc, 0x28715139d7364f73},   // mov w12, #0x2c08; str q0, [x20, x12]; str x15, [x20, #0x2c18]
        [ST_UPGRADE] = {0x10ab54cc8, 0x40,  0x39f66bb9ec318c7c},   // returns through x8
        [ST_DROP] = {0x103aafec4, 0x40,  0x7c4d87ca34e4adcb},
        [ST_UPDATE] = {0x10a9e7b14, 0x40,  0xf4bdfa98f210468a},
        [ST_INSERT] = {0x103b71aac, 0x100, 0xf37118b8dfc078e9},   // whole
     },
     .start = {
        [CB_PART]     = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
     },
     .data = {
        [ST_PANE_TYPE] = {0x110cb4da0, 0x10, 0xbbc09f99db8c3f2a}, // TypeId of ChatPaneView
        [ST_PANE_NAME] = {0x110cc311d, 0x2e, 0x18f3c9b05e448d8e},
        [ST_EDITOR_NAME] = {0x110cc32a6, 0x36, 0x7567670630a6b87b},
        [ST_VTABLE] = {0x119f6b090, 0x18, 0xf1ce125072bc1815},   // {no drop, 0x18, 8}
        [ST_EDITOR] = {0x103c85270, 0x4, 0x99ba7ac0c8704f60},   // mov w8, #0x1a80, in GifPaste's GP_SEND
     }},
#endif
    {0},
};
