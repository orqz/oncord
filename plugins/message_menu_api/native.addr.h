// SPDX-License-Identifier: GPL-3.0-or-later

enum { MM_BUILD, MM_PROPS, MM_WITH_ID, MM_WITH_ICON, MM_GROW, MM_CORE, MM_FLATTEN, MM_SUBNEW, MM_NFN };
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
     },
     .start = {
        [MM_BUILD] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0x08, 0x12, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; mov eax, 0x1208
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
     },
     .start = {
        [MM_BUILD] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
     }},
#endif
    {0},
};
