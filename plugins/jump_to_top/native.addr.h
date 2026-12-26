// SPDX-License-Identifier: GPL-3.0-or-later
// JumpToTop: the pins button at the top of a channel, and Phoenix's own jump to a message.
#include "../../preload/native/chat_bar.h"
#include "../../preload/native/chat_pane.h"

// JT_PINS     (out: AnyElement, &props, window, app), the only direct caller of the pins button's
//             builder ("tb-pins"). Every channel with pins has that button.
// JT_CHANNEL  (&Workspace, &App) -> Option<channel id>: the open one
// JT_JUMP     (&mut Workspace, channel id, message id, 1, window, cx): opens the channel at a message.
//             It asks the channel's kind (0x15 is a forum post) and hands on to one of two jumps.
// The rest: chat_bar.h (NEW, INTO_ANY, TIP) and view.h (UPGRADE, DROP, UPDATE)
enum { JT_PINS, JT_NEW, JT_INTO_ANY, JT_TIP, JT_UPGRADE, JT_DROP, JT_UPDATE, JT_CHANNEL, JT_JUMP, JT_NFN };
enum { JT_TYPE, JT_NAME, JT_NDATA };
#define JT_NAME_LEN 0x2f

static const struct native_build JT_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [JT_PINS]     = {0x11da9be4, 0x40, 0x6a450d673173aaa1},
        [JT_NEW]      = {0x12bf59a1, 0x40, 0x0960ed21ec378efb},
        [JT_INTO_ANY] = {0x15152ea0, 0x40, 0x1a6e2a67879e991b},
        [JT_TIP]      = {0x14bc4b00, 0x40, 0x9c379ff2f49afe3e},
        [JT_UPGRADE]  = {0x166b77d0, 0x40, 0x0500c022c534faaf},
        [JT_DROP]     = {0xe6abae0, 0x40, 0x90c3cb56fcc16e44},
        [JT_UPDATE]   = {0x16698000, 0x40, 0xafb5391bc6db0a93},
        [JT_CHANNEL]  = {0x11d460d1, 0x40, 0xa606ede7a3daead3},
        [JT_JUMP]     = {0xb6365ce, 0x40, 0x029e5f2f28e0f340},
     },
     .start = {
        [JT_PINS] = START(0x41, 0x56, 0x53, 0x50, 0x48, 0x89, 0xc8, 0x49, 0x89, 0xd2, 0x49, 0x89, 0xf3, 0x48, 0x89, 0xfb),   // push r14, rbx, rax; mov rax, rcx; mov r10, rdx; mov r11, rsi; mov rbx, rdi
     },
     .data = {
        [JT_TYPE] = {0x176c370, 0x10, 0x2b38d0f8467c11e3},   // TypeId of Workspace
        [JT_NAME] = {0x1965f52, 0x2f, 0x8974215c17623430},   // "discord_desktop_workspace::workspace::Workspace"
     }},
    {"2.0.102170",
     .fn = {
        [JT_PINS]     = {0x11da9f24, 0x40, 0x6a454d6731741761},
        [JT_NEW]      = {0x12bf5ce1, 0x40, 0x0960ed21ec378efb},
        [JT_INTO_ANY] = {0x151531e0, 0x40, 0x6e7e214795936ba1},
        [JT_TIP]      = {0x14bc4e40, 0x40, 0x0a316ed3965e8af6},
        [JT_UPGRADE]  = {0x166b7b10, 0x40, 0x0500c022c534faaf},
        [JT_DROP]     = {0xe6abe20, 0x40, 0xde7564da38a21622},
        [JT_UPDATE]   = {0x16698340, 0x40, 0xafb5391bc6db0a93},
        [JT_CHANNEL]  = {0x11d46411, 0x40, 0xbcd456e0c97f0263},
        [JT_JUMP]     = {0xb63690e, 0x40, 0x89d9a6d3a5d8f6cb},
     },
     .start = {
        [JT_PINS] = START(0x41, 0x56, 0x53, 0x50, 0x48, 0x89, 0xc8, 0x49, 0x89, 0xd2, 0x49, 0x89, 0xf3, 0x48, 0x89, 0xfb),   // push r14, rbx, rax; mov rax, rcx; mov r10, rdx; mov r11, rsi; mov rbx, rdi
     },
     .data = {
        [JT_TYPE] = {0x176c470, 0x10, 0x2b38d0f8467c11e3},   // TypeId of Workspace
        [JT_NAME] = {0x1966072, 0x2f, 0x8974215c17623430},   // "discord_desktop_workspace::workspace::Workspace"
     }},
    {"2.0.102204",
     .fn = {
        [JT_PINS]     = {0x11db0264, 0x40, 0x6a44dd6731735911},
        [JT_NEW]      = {0x12bfc021, 0x40, 0x0960ed21ec378efb},
        [JT_INTO_ANY] = {0x1515c830, 0x40, 0xb04c4cade360f089},
        [JT_TIP]      = {0x14bce490, 0x40, 0x3ebeea8d2e2a7f07},
        [JT_UPGRADE]  = {0x166c1150, 0x40, 0x0500c022c534faaf},
        [JT_DROP]     = {0xe6adde0, 0x40, 0x66bdc7ddfe893870},
        [JT_UPDATE]   = {0x166a1980, 0x40, 0xafb5391bc6db0a93},
        [JT_CHANNEL]  = {0x11d4c751, 0x40, 0x464c176bbd392877},
        [JT_JUMP]     = {0xb6388ce, 0x40, 0xb7a733d89109c127},
     },
     .start = {
        [JT_PINS] = START(0x41, 0x56, 0x53, 0x50, 0x48, 0x89, 0xc8, 0x49, 0x89, 0xd2, 0x49, 0x89, 0xf3, 0x48, 0x89, 0xfb),   // push r14, rbx, rax; mov rax, rcx; mov r10, rdx; mov r11, rsi; mov rbx, rdi
     },
     .data = {
        [JT_TYPE] = {0x176cc70, 0x10, 0x2b38d0f8467c11e3},   // TypeId of Workspace
        [JT_NAME] = {0x1966952, 0x2f, 0x8974215c17623430},   // "discord_desktop_workspace::workspace::Workspace"
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [JT_PINS]     = {0x8d0a447, 0x40, 0x0b5057e56454467f},
        [JT_NEW]      = {0xe08253a, 0x40, 0xd6e689b3d4969a9f},
        [JT_INTO_ANY] = {0xb060660, 0x40, 0x1478f0b5d45ba9b4},
        [JT_TIP]      = {0xa5a29a0, 0x40, 0x0b0b9b3a92985010},
        [JT_UPGRADE]  = {0xb92fe40, 0x40, 0xb20e81a79f759797},
        [JT_DROP]     = {0x773b, 0x40, 0x6e9cfa65916683aa},
        [JT_UPDATE]   = {0xb927da0, 0x40, 0x101f433678753118},
        [JT_CHANNEL]  = {0x89bd132, 0x40, 0xcffd14ca4c883515},
        [JT_JUMP]     = {0xa1092d, 0x40, 0x3bd0fb5ae27d82c2},
     },
     .start = {
        [JT_PINS] = START(0x55, 0x56, 0x48, 0x83, 0xec, 0x58, 0x48, 0x8d, 0x6c, 0x24, 0x50, 0x48, 0xc7, 0x45, 0x00, 0xfe, 0xff, 0xff, 0xff),   // two pushes, 0x58 of stack, rbp = rsp + 0x50, [rbp] = -2
     },
     .data = {
        [JT_TYPE] = {0x141102a0, 0x10, 0x2b38d0f8467c11e3},   // TypeId of Workspace
        [JT_NAME] = {0x14113167, 0x2f, 0x8974215c17623430},   // "discord_desktop_workspace::workspace::Workspace"
     }},
    {"2.0.102170",
     .fn = {
        [JT_PINS]     = {0x8d0a447, 0x40, 0x0b5057e56454467f},
        [JT_NEW]      = {0xe0a325a, 0x40, 0xd6e689b3d4969a9f},
        [JT_INTO_ANY] = {0xb060660, 0x40, 0xae87d15aa708cec3},
        [JT_TIP]      = {0xa5a29a0, 0x40, 0x3248f00c1b28a1b7},
        [JT_UPGRADE]  = {0xb92fe40, 0x40, 0xb20e81a79f759797},
        [JT_DROP]     = {0x773b, 0x40, 0x6e9cfa65916683aa},
        [JT_UPDATE]   = {0xb927da0, 0x40, 0x101f433678753118},
        [JT_CHANNEL]  = {0x89bd132, 0x40, 0x671bd5bb4c7d3f5e},
        [JT_JUMP]     = {0xa1092d, 0x40, 0x3bd0fb5ae27d82c2},
     },
     .start = {
        [JT_PINS] = START(0x55, 0x56, 0x48, 0x83, 0xec, 0x58, 0x48, 0x8d, 0x6c, 0x24, 0x50, 0x48, 0xc7, 0x45, 0x00, 0xfe, 0xff, 0xff, 0xff),   // two pushes, 0x58 of stack, rbp = rsp + 0x50, [rbp] = -2
     },
     .data = {
        [JT_TYPE] = {0x141152b0, 0x10, 0x2b38d0f8467c11e3},   // TypeId of Workspace
        [JT_NAME] = {0x14118177, 0x2f, 0x8974215c17623430},   // "discord_desktop_workspace::workspace::Workspace"
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [JT_PINS]     = {0x107205f48, 0x40, 0x2d51bb82a44aeee2},
        [JT_NEW]      = {0x10811ddb4, 0x40, 0x12c44c177c913188},
        [JT_INTO_ANY] = {0x109d5f088, 0x40, 0x91b9e2c36ce6af69},
        [JT_TIP]      = {0x109730994, 0x40, 0x9b1048dea93d2f58},
        [JT_UPGRADE]  = {0x10ab54cc8, 0x40, 0x39f66bb9ec318c7c},
        [JT_DROP]     = {0x103aafec4, 0x40, 0x39a6555d8c6e57e9},
        [JT_UPDATE]   = {0x10a9e7b14, 0x40, 0xf4bdfa98f210468a},
        [JT_CHANNEL]  = {0x106f96b48, 0x40, 0x91b4cd1cb05d5e3f},
        [JT_JUMP]     = {0x10077f950, 0x40, 0x39eda2c9d39a091e},
     },
     .start = {
        [JT_PINS] = START(A64(0xa9be4ff4), A64(0xa9017bfd), A64(0x910043fd), A64(0xaa0203e7)),   // stp x20, x19, [sp, #-0x20]!; stp x29, x30, [sp, #0x10]; add x29, sp, #0x10; mov x7, x2
     },
     .data = {
        [JT_TYPE] = {0x1109ef498, 0x10, 0x2b38d0f8467c11e3},   // TypeId of Workspace
        [JT_NAME] = {0x1109b4cd1, 0x2f, 0x8974215c17623430},   // "discord_desktop_workspace::workspace::Workspace"
     }},
    {"2.0.102170",
     .fn = {
        [JT_PINS]     = {0x107205f48, 0x40, 0x2d51bb82a44aeee2},
        [JT_NEW]      = {0x10811ddd8, 0x40, 0x12c44c177c913188},
        [JT_INTO_ANY] = {0x109d5f088, 0x40, 0x106e019046fa9ba3},
        [JT_TIP]      = {0x109730994, 0x40, 0x9b1048dea93d2f58},
        [JT_UPGRADE]  = {0x10ab54cc8, 0x40, 0x39f66bb9ec318c7c},
        [JT_DROP]     = {0x103aafec4, 0x40, 0x7c4d87ca34e4adcb},
        [JT_UPDATE]   = {0x10a9e7b14, 0x40, 0xf4bdfa98f210468a},
        [JT_CHANNEL]  = {0x106f96b48, 0x40, 0x91b4cd1cb05d5e3f},
        [JT_JUMP]     = {0x10077f950, 0x40, 0x39eda2c9d39a091e},
     },
     .start = {
        [JT_PINS] = START(A64(0xa9be4ff4), A64(0xa9017bfd), A64(0x910043fd), A64(0xaa0203e7)),   // stp x20, x19, [sp, #-0x20]!; stp x29, x30, [sp, #0x10]; add x29, sp, #0x10; mov x7, x2
     },
     .data = {
        [JT_TYPE] = {0x1109f00a8, 0x10, 0x2b38d0f8467c11e3},   // TypeId of Workspace
        [JT_NAME] = {0x1109b58e1, 0x2f, 0x8974215c17623430},   // "discord_desktop_workspace::workspace::Workspace"
     }},
#endif
    {0},
};
