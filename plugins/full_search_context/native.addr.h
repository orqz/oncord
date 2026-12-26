// SPDX-License-Identifier: GPL-3.0-or-later
// FullSearchContext: where Phoenix builds the menu of a search result
// (nav/menus/message_search.rs).

// FSC_BUILD  the one function loading both "COPY_ID_MESSAGE" and "SEARCH_WITH_GOOGLE". Seven
//            arguments, no float: out (Vec<MenuItem>, also returned; macOS x8), the input, then
//            five passed on as they are. Input: +0x1f0 the channel id, +0x1e8 the message id.
// The others are MessageMenuAPI's item helpers and layout (message_menu_api/native.addr.h).

enum { FSC_BUILD, FSC_PROPS, FSC_WITH_ID, FSC_WITH_ICON, FSC_GROW, FSC_CORE, FSC_NFN };
enum { FSC_NDATA };

static const struct native_build FSC_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [FSC_BUILD]     = {0xb642b99,  0x40,  0x461c79aad3715378},
        [FSC_PROPS]     = {0x1403dba6, 0x40,  0xa56e3d62f3087d4c},
        [FSC_WITH_ID]   = {0x11ac6b76, 0x40,  0x2cced85db0a2aab0},
        [FSC_WITH_ICON] = {0x11d9f621, 0x40,  0xd99bb5672905e436},
        [FSC_GROW]      = {0x11da5fa0, 0x40,  0x931a92c5f0dc6fb6},
        [FSC_CORE]      = {0xe731fed,  0x8f,  0x2885f936bae9ac46},   // whole
     },
     .start = {
        [FSC_BUILD] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x38, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xa38
     }},
    {"2.0.102170",
     .fn = {
        [FSC_BUILD]     = {0xb642ed9,  0x40,  0x1f1681d180ada911},
        [FSC_PROPS]     = {0x1403dee6, 0x40,  0xa56e3d62f3087d4c},
        [FSC_WITH_ID]   = {0x11ac6eb6, 0x40,  0xd366bd0b65860ad5},
        [FSC_WITH_ICON] = {0x11d9f961, 0x40,  0xad8c7765ed9604b3},
        [FSC_GROW]      = {0x11da62e0, 0x40,  0xc8d504238cdc901e},
        [FSC_CORE]      = {0xe73232d,  0x8f,  0x71e85902c8b26d8d},   // whole
     },
     .start = {
        [FSC_BUILD] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x38, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xa38
     }},
    {"2.0.102204",
     .fn = {
        [FSC_BUILD]     = {0xb644e99,  0x40,  0x2e4fa80126126698},
        [FSC_PROPS]     = {0x14047566, 0x40,  0xa56e3d62f3087d4c},
        [FSC_WITH_ID]   = {0x11acd1f6, 0x40,  0x628cfea22a362295},
        [FSC_WITH_ICON] = {0x11da5ca1, 0x40,  0x3b430e663ebceb45},
        [FSC_GROW]      = {0x11dac620, 0x40,  0xa5efa7e08cdfbc4e},
        [FSC_CORE]      = {0xe7342ed,  0x8f,  0xa4bd550cbf391033},   // whole
     },
     .start = {
        [FSC_BUILD] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x38, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xa38
     }},
    {"2.0.102217",
     .fn = {
        [FSC_BUILD]     = {0xb95e85e,  0x40,  0x29069daabeaad79c},
        [FSC_PROPS]     = {0x14a890e3, 0x40,  0xa56e3d62f3087d4c},
        [FSC_WITH_ID]   = {0x123715bf, 0x40,  0x46fcdbdc6a27a124},
        [FSC_WITH_ICON] = {0x1262b3aa, 0x40,  0x8d1c9d66fe1c3ad6},
        [FSC_GROW]      = {0x10150800, 0x40,  0xc9928f8e810ef8e9},
        [FSC_CORE]      = {0xe468005,  0x8f,  0x7cb5c73155f999f6},   // whole
     },
     .start = {
        [FSC_BUILD] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x38, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xa38
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [FSC_BUILD]     = {0xa22d30,   0x40,  0xe552e023b833f9b4},
        [FSC_PROPS]     = {0xa0c6b23,  0x40,  0xcb070d5ef96b60a2},
        [FSC_WITH_ID]   = {0x8b5f315,  0x40,  0x135022859cb1a3dd},
        [FSC_WITH_ICON] = {0x8d054f2,  0x40,  0x59706a9f3fbd602c},
        [FSC_GROW]      = {0x8a33990,  0x40,  0xb811647c8f8eb552},
        [FSC_CORE]      = {0x633fe06,  0x80,  0xadb1e93dde41044e},   // whole
     },
     .start = {
        [FSC_BUILD] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xaa8
     }},
    {"2.0.102170",
     .fn = {
        [FSC_BUILD]     = {0xa22d30,   0x40,  0xe552e023b833f9b4},
        [FSC_PROPS]     = {0xa0c6b23,  0x40,  0xcb070d5ef96b60a2},
        [FSC_WITH_ID]   = {0x8b5f315,  0x40,  0x5653e879488cb3ea},
        [FSC_WITH_ICON] = {0x8d054f2,  0x40,  0x59706a9f3fbd602c},
        [FSC_GROW]      = {0x8a33990,  0x40,  0xd77e9a5b644fecd9},
        [FSC_CORE]      = {0x633fe06,  0x80,  0x8630290942a0d30b},   // whole
     },
     .start = {
        [FSC_BUILD] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xaa8
     }},
    {"2.0.102217",
     .fn = {
        [FSC_BUILD]     = {0x889320,   0x40,  0xe552e023b833f9b4},
        [FSC_PROPS]     = {0xad30738,  0x40,  0xcb070d5ef96b60a2},
        [FSC_WITH_ID]   = {0x904330c,  0x40,  0x3daf07bf4988fbd6},
        [FSC_WITH_ICON] = {0x91fa48d,  0x40,  0x59706a9f3fbd602c},
        [FSC_GROW]      = {0x65dcc40,  0x40,  0xb05e452c6cea3518},
        [FSC_CORE]      = {0x57d488e,  0x80,  0xbaf7a2d497417efc},   // whole
     },
     .start = {
        [FSC_BUILD] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xaa8
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [FSC_BUILD]     = {0x10078bea8, 0x40,  0xc981a3c7c9364618},
        [FSC_PROPS]     = {0x10921bcb4, 0x40,  0xab557b54df9b3244},
        [FSC_WITH_ID]   = {0x107097a74, 0x40,  0x63f1aa9e832e0782},
        [FSC_WITH_ICON] = {0x1071ff8b4, 0x40,  0x93de941a96164d92},
        [FSC_GROW]      = {0x107202248, 0x30,  0xae255ae524e0fdb1},   // whole
        [FSC_CORE]      = {0x103859110, 0x90,  0x489834279dcb6db7},   // whole
     },
     .start = {
        [FSC_BUILD] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
     }},
    {"2.0.102170",
     .fn = {
        [FSC_BUILD]     = {0x10078bea8, 0x40,  0xc981a3c7c9364618},
        [FSC_PROPS]     = {0x10921bcb4, 0x40,  0xab557b54df9b3244},
        [FSC_WITH_ID]   = {0x107097a74, 0x40,  0x229d5758919f7091},
        [FSC_WITH_ICON] = {0x1071ff8b4, 0x40,  0x93de941a96164d92},
        [FSC_GROW]      = {0x107202248, 0x30,  0xdbcc824015d13bc2},   // whole
        [FSC_CORE]      = {0x103859110, 0x90,  0x763cead97a0a3fc0},   // whole
     },
     .start = {
        [FSC_BUILD] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
     }},
    {"2.0.102217",
     .fn = {
        [FSC_BUILD]     = {0x1006fafd8, 0x40,  0xc981a3c7c9364618},
        [FSC_PROPS]     = {0x109893fe8, 0x40,  0xab557b54df9b3244},
        [FSC_WITH_ID]   = {0x107329374, 0x40,  0x764ca8b743532fc7},
        [FSC_WITH_ICON] = {0x1074a104c, 0x40,  0x93de941a96164d92},
        [FSC_GROW]      = {0x105263610, 0x30,  0xaf1ddbb7a0d51409},   // whole
        [FSC_CORE]      = {0x1031e71e4, 0x90,  0xb15ac3127c4f52d4},   // whole
     },
     .start = {
        [FSC_BUILD] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
     }},
#endif
    {0},
};
