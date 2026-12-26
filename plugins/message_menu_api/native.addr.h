// SPDX-License-Identifier: GPL-3.0-or-later
// MessageMenuAPI: where Phoenix builds a message's right-click menu. Which functions to look for
// came from Sunbird's menu locator (facts only).

// MM_BUILD      build(out: &mut Vec<MenuItem>, input: &Input, a, b, f32, c, d) -> out: the one big
//               function loading the bare "MessageContextMenu". Input: +0x80 the message, +0x90 the
//               channel id, +0x98 the message id.
// MM_PROPS      MenuItemProps::new(out, &SharedString label, u8, u8), 0x1f0 bytes: the label at
//               +0x90, the icon at +0x1d8 (0xffff: none), the two bytes at +0x1e0 / +0x1e1. What
//               every item constructor calls first.
// MM_WITH_ID    MenuItem::with_id(out, item, &str ptr, len): the call after an item's constructor
//               ("copy", 4)
// MM_WITH_ICON  MenuItem::with_icon(out, item, u16 icon): the call after with_id (0x99 for Copy)
// MM_GROW       RawVec<MenuItem>::grow_one(&mut Vec): called before each 0x220-byte copy in
//               MM_FLATTEN

// MM_CORE       MenuItem::new's core, only checked: the layout we write ourselves. 0x220 bytes: tag
//               2 (Action) at +0, +0x08 = 0, the click handler Rc<dyn Fn> at +0x10 (data) / +0x18
//               (vtable), the props at +0x20.
// MM_FLATTEN    only checked: what the builder ends on. A separator is an item whose only word is
//               tag 4.
// MM_SUBNEW     MenuItem::submenu(out, label, builder), the MM_PROPS caller that stores tag 1: the
//               builder Rc<dyn Fn() -> Vec<MenuItem>> at +0x08 (vtable +0x10), 2 at +0x18, the
//               props at +0x30

// MM_SOURCE     source(out, &item): the file that "Save Image" saves, its address first as pointer and
//               length (0: none). A jump table on the item's kind, +0x10. MM_BUILD calls its one caller
//               with the input's +0xa8.

// Further in Input: +0x10 the marked text (Option<String>), +0x60 the emoji, +0xa8 the picture. From what
// MM_BUILD tests before "SEARCH_WITH_GOOGLE", the favourite row and "copy-image", the same on all three.

// A click handler's vtable is a dyn Fn's: drop, size, align, call_once, call_mut, call (+0x28):
// call(&data, event, window, app). arm64: every constructor returns through x8, and MM_BUILD takes
// out in x8.

enum { MM_BUILD, MM_PROPS, MM_WITH_ID, MM_WITH_ICON, MM_GROW, MM_CORE, MM_FLATTEN, MM_SUBNEW, MM_SOURCE, MM_NFN };
enum { MM_NDATA };

static const struct native_build MM_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [MM_BUILD]     = {0xe9b692a,  0x40,  0xd8bb7b739bd7e94b},
        [MM_PROPS]     = {0x1403dba6, 0x40,  0xa56e3d62f3087d4c},
        [MM_WITH_ID]   = {0x11ac6b76, 0x40,  0x2cced85db0a2aab0},
        [MM_WITH_ICON] = {0x11d9f621, 0x40,  0xd99bb5672905e436},
        [MM_GROW]      = {0x11da5fa0, 0x40,  0x931a92c5f0dc6fb6},
        [MM_CORE]      = {0xe731fed,  0x8f,  0x2885f936bae9ac46},   // whole
        [MM_FLATTEN]   = {0x11bfc37a, 0x1c9, 0x6a759749b311a4f3},   // whole
        [MM_SUBNEW]    = {0xe730700,  0x91,  0x4adc1c9314e227b8},   // whole
        [MM_SOURCE]    = {0x1646c7b5, 0x164, 0xe4630725e9fd40b3},   // whole
     },
     .start = {
        [MM_BUILD] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x1000
     }},
    {"2.0.102170",
     .fn = {
        [MM_BUILD]     = {0xe9b6c6a,  0x40,  0xd8bb7b739bd7e94b},
        [MM_PROPS]     = {0x1403dee6, 0x40,  0xa56e3d62f3087d4c},
        [MM_WITH_ID]   = {0x11ac6eb6, 0x40,  0xd366bd0b65860ad5},
        [MM_WITH_ICON] = {0x11d9f961, 0x40,  0xad8c7765ed9604b3},
        [MM_GROW]      = {0x11da62e0, 0x40,  0xc8d504238cdc901e},
        [MM_CORE]      = {0xe73232d,  0x8f,  0x71e85902c8b26d8d},   // whole
        [MM_FLATTEN]   = {0x11bfc6ba, 0x1c9, 0x7be52fd3ea89c4d8},   // whole
        [MM_SUBNEW]    = {0xe730a40,  0x91,  0x9a97214252ca7ff7},   // whole
        [MM_SOURCE]    = {0x1646caf5, 0x164, 0xe0f07ed860ea4478},   // whole
     },
     .start = {
        [MM_BUILD] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x1000
     }},
    {"2.0.102204",
     .fn = {
        [MM_BUILD]     = {0xe9b8c2a,  0x40,  0xd8bb7b739bd7e94b},
        [MM_PROPS]     = {0x14047566, 0x40,  0xa56e3d62f3087d4c},
        [MM_WITH_ID]   = {0x11acd1f6, 0x40,  0x628cfea22a362295},
        [MM_WITH_ICON] = {0x11da5ca1, 0x40,  0x3b430e663ebceb45},
        [MM_GROW]      = {0x11dac620, 0x40,  0xa5efa7e08cdfbc4e},
        [MM_CORE]      = {0xe7342ed,  0x8f,  0xa4bd550cbf391033},   // whole
        [MM_FLATTEN]   = {0x11c029fa, 0x1c9, 0xd45cfce47607f47b},   // whole
        [MM_SUBNEW]    = {0xe732a00,  0x91,  0xf5d4a2ec3833b14c},   // whole
        [MM_SOURCE]    = {0x16476135, 0x164, 0x6274ffa49c68102f},   // whole
     },
     .start = {
        [MM_BUILD] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x1000
     }},
    {"2.0.102217",
     .fn = {
        [MM_BUILD]     = {0xe6f6363,  0x40,  0xec201c4d46e7ca73},
        [MM_PROPS]     = {0x14a890e3, 0x40,  0xa56e3d62f3087d4c},
        [MM_WITH_ID]   = {0x123715bf, 0x40,  0x46fcdbdc6a27a124},
        [MM_WITH_ICON] = {0x1262b3aa, 0x40,  0x8d1c9d66fe1c3ad6},
        [MM_GROW]      = {0x10150800, 0x40,  0xc9928f8e810ef8e9},
        [MM_CORE]      = {0xe468005,  0x8f,  0x7cb5c73155f999f6},   // whole
        [MM_FLATTEN]   = {0x1249c7d4, 0x1c9, 0x3787b0d336334259},   // whole
        [MM_SUBNEW]    = {0xe46656b,  0x91,  0x3f7d24a45b8077b8},   // whole
        [MM_SOURCE]    = {0x17046755, 0x164, 0xb609ce794a000057},   // whole
     },
     .start = {
        [MM_BUILD] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x1000
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [MM_BUILD]     = {0x60f0a8a,  0x40,  0xe8f11be10562a128},
        [MM_PROPS]     = {0xa0c6b23,  0x40,  0xcb070d5ef96b60a2},
        [MM_WITH_ID]   = {0x8b5f315,  0x40,  0x135022859cb1a3dd},
        [MM_WITH_ICON] = {0x8d054f2,  0x40,  0x59706a9f3fbd602c},
        [MM_GROW]      = {0x8a33990,  0x40,  0xb811647c8f8eb552},
        [MM_CORE]      = {0x633fe06,  0x80,  0xadb1e93dde41044e},   // whole
        [MM_FLATTEN]   = {0x8c1a3e3,  0x1a0, 0xd5257a79eb526fbf},   // whole
        [MM_SUBNEW]    = {0x29c3e47,  0x8a,  0xce7363954e857bce},   // whole
        [MM_SOURCE]    = {0xeb103ec, 0x16f, 0xb3bc919c70e4e102},   // whole
     },
     .start = {
        [MM_BUILD] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0x08, 0x12, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; mov eax, 0x1208
     }},
    {"2.0.102170",
     .fn = {
        [MM_BUILD]     = {0x60f0a8a,  0x40,  0x20ce9e8afe3e22ef},
        [MM_PROPS]     = {0xa0c6b23,  0x40,  0xcb070d5ef96b60a2},
        [MM_WITH_ID]   = {0x8b5f315,  0x40,  0x5653e879488cb3ea},
        [MM_WITH_ICON] = {0x8d054f2,  0x40,  0x59706a9f3fbd602c},
        [MM_GROW]      = {0x8a33990,  0x40,  0xd77e9a5b644fecd9},
        [MM_CORE]      = {0x633fe06,  0x80,  0x8630290942a0d30b},   // whole
        [MM_FLATTEN]   = {0x8c1a3e3,  0x1a0, 0xfdbea212a79f94ae},   // whole
        [MM_SUBNEW]    = {0x29c3e47,  0x8a,  0x76c6cc7aad076cc9},   // whole
        [MM_SOURCE]    = {0xeb3103c, 0x16f, 0xc7af320e288ef4aa},   // whole
     },
     .start = {
        [MM_BUILD] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0x08, 0x12, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; mov eax, 0x1208
     }},
    {"2.0.102217",
     .fn = {
        [MM_BUILD]     = {0x5956c5a,  0x40,  0x0c135c34a3c475a8},
        [MM_PROPS]     = {0xad30738,  0x40,  0xcb070d5ef96b60a2},
        [MM_WITH_ID]   = {0x904330c,  0x40,  0x3daf07bf4988fbd6},
        [MM_WITH_ICON] = {0x91fa48d,  0x40,  0x59706a9f3fbd602c},
        [MM_GROW]      = {0x65dcc40,  0x40,  0xb05e452c6cea3518},
        [MM_CORE]      = {0x57d488e,  0x80,  0xbaf7a2d497417efc},   // whole
        [MM_FLATTEN]   = {0x91017ca,  0x1a0, 0xc0fcedd1ad25a550},   // whole
        [MM_SUBNEW]    = {0x2443c9e,  0x8a,  0x1186941fd1db233a},   // whole
        [MM_SOURCE]    = {0xfd91452, 0x16f, 0x0645d351f658d562},   // whole
     },
     .start = {
        [MM_BUILD] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0x38, 0x11, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; mov eax, 0x1138
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [MM_BUILD]     = {0x103c3e64c, 0x40,  0x80d21d833c2f52a4},
        [MM_PROPS]     = {0x10921bcb4, 0x40,  0xab557b54df9b3244},
        [MM_WITH_ID]   = {0x107097a74, 0x40,  0x63f1aa9e832e0782},
        [MM_WITH_ICON] = {0x1071ff8b4, 0x40,  0x93de941a96164d92},
        [MM_GROW]      = {0x107202248, 0x30,  0xae255ae524e0fdb1},   // whole
        [MM_CORE]      = {0x103859110, 0x90,  0x489834279dcb6db7},   // whole
        [MM_FLATTEN]   = {0x10713c404, 0x190, 0x9d4eafd927c6fa23},   // whole
        [MM_SUBNEW]    = {0x103857744, 0x98,  0x0c12b3c1217fecd2},   // whole
        [MM_SOURCE]    = {0x10a90367c, 0xf8, 0x001c2b791a2c0cc4},   // whole
     },
     .start = {
        [MM_BUILD] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
     }},
    {"2.0.102170",
     .fn = {
        [MM_BUILD]     = {0x103c3e64c, 0x40,  0x80d21d833c2f52a4},
        [MM_PROPS]     = {0x10921bcb4, 0x40,  0xab557b54df9b3244},
        [MM_WITH_ID]   = {0x107097a74, 0x40,  0x229d5758919f7091},
        [MM_WITH_ICON] = {0x1071ff8b4, 0x40,  0x93de941a96164d92},
        [MM_GROW]      = {0x107202248, 0x30,  0xdbcc824015d13bc2},   // whole
        [MM_CORE]      = {0x103859110, 0x90,  0x763cead97a0a3fc0},   // whole
        [MM_FLATTEN]   = {0x10713c404, 0x190, 0xee8135635228f5fe},   // whole
        [MM_SUBNEW]    = {0x103857744, 0x98,  0x90488a26d3f65309},   // whole
        [MM_SOURCE]    = {0x10a90367c, 0xf8, 0x001c2b791a2c0cc4},   // whole
     },
     .start = {
        [MM_BUILD] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
     }},
#endif
    {0},
};
