// SPDX-License-Identifier: GPL-3.0-or-later
// Oneko: where the cat is drawn and where the mouse is. The drawing functions are the same rows as
// InAppNotices', whose native.addr.h says how each was found.

// ONK_MOUSE  where Window::dispatch_event (CP_DISPATCH) keeps the position of a MouseMove
//            (PlatformInput tag 13, two f32 at +4): in the Window at +0x4300 (Linux) / +0x42e0
//            (Windows, macOS), in logical pixels. Only checked: the offset is in its bytes.

// macOS, found from the Linux twins:
//   OVERLAYS      the Vec comes back through x8; a, b in x0, x1, scope w2, window x3, cx x4
//   NODE_STYLE    what NODE_FLEX (0x105eab678) calls first
//   APP_NOTIFY    the one function with window.rs's Location 274 alone: (app, id lo, id hi)
//   STYLE_DEBUG   the one function loading "StyleRefinement": the same offsets as Linux
//   the others    as macos/native_builds.h has them (DIV_NEW: no Location, out in x8)

enum {
    ONK_OVERLAYS, ONK_DIV_NEW, ONK_DIV_INTO_ANY, ONK_CHILDREN_PUSH, ONK_RUST_ALLOC,
    ONK_RUST_DEALLOC, ONK_DIV_FLEX, ONK_STYLE_DEBUG, ONK_APP_NOTIFY, ONK_MOUSE, ONK_NFN,
    // optional: the cat on the sign-in screen too (sitting in its corner)
    ONK_AUTH_PAGE = ONK_NFN, ONK_NODE_STYLE,
    // Linux only: polling::Poller::wait, redraw.h's tick and rd_after
    ONK_WAIT,
};
enum { ONK_NDATA };

#if NATIVE_LINUX
#define ONK_MOUSE_POS 0x4300
#else
#define ONK_MOUSE_POS 0x42e0   // Windows and macOS
#endif

static const struct native_build ONK_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [ONK_OVERLAYS]      = {0x11d602de, 0x40,  0x418829492f88fd55},
        [ONK_DIV_NEW]       = {0x1671b3a0, 0x40,  0x1b924889bd0f4e09},
        [ONK_DIV_INTO_ANY]  = {0x164f8c70, 0x40,  0x792f79cac22cc95d},
        [ONK_CHILDREN_PUSH] = {0x165bbc20, 0x40,  0x5efcd8ff4eda605d},
        [ONK_RUST_ALLOC]    = {0xfde4146,  0x40,  0xaa0f0ddb7c2101ca},
        [ONK_RUST_DEALLOC]  = {0xfde41a5,  0x2d,  0x2f57e32cd23f58e5},   // the whole function
        [ONK_DIV_FLEX]      = {0x16760120, 0x40,  0x3911233cffb23cf7},
        [ONK_STYLE_DEBUG]   = {0x167487b0, 0xab0, 0xa264eeeee4e02ccc},   // the whole function
        [ONK_APP_NOTIFY]    = {0x166a2580, 0x40,  0xcdcc3d5dd8ee6ac9},
        [ONK_MOUSE]         = {0x166d6912, 0x11,  0x8f9629ab58d85199},   // movsd xmm0, [rsi + 4]; mov rcx, [rsp]; movsd [rcx + 0x4300], xmm0
        [ONK_AUTH_PAGE]     = {0x1195cfc0, 0x40,  0x30bc3557bb49e0d3},
        [ONK_NODE_STYLE]    = {0xb1079c2,  0x7a,  0x0cbba21df3cd5971},   // the whole function
        [ONK_WAIT]          = {0x189ef94a, 0x40,  0x7f5fe6232d446847},   // as call_timer's PANEL_WAIT
     },
     .start = {
        [ONK_OVERLAYS] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x78, 0x09, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x978
        [ONK_AUTH_PAGE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x38, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x238
        [ONK_WAIT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp, r15, r14, rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
     }},
    {"2.0.102170",
     .fn = {
        [ONK_OVERLAYS]      = {0x11d6061e, 0x40,  0x418829492f88fd55},
        [ONK_DIV_NEW]       = {0x1671b6e0, 0x40,  0x1b924889bd0f4e09},
        [ONK_DIV_INTO_ANY]  = {0x164f8fb0, 0x40,  0x792f79cac22cc95d},
        [ONK_CHILDREN_PUSH] = {0x165bbf60, 0x40,  0x5efcd8ff4eda605d},
        [ONK_RUST_ALLOC]    = {0xfde4486,  0x40,  0xccd45e204307697f},
        [ONK_RUST_DEALLOC]  = {0xfde44e5,  0x2d,  0x72c977ff183f9949},   // the whole function
        [ONK_DIV_FLEX]      = {0x16760460, 0x40,  0xda61070049169708},
        [ONK_STYLE_DEBUG]   = {0x16748af0, 0xab0, 0xd058a45804870bfa},   // the whole function
        [ONK_APP_NOTIFY]    = {0x166a28c0, 0x40,  0x4baa27acc4c3e513},
        [ONK_MOUSE]         = {0x166d6c52, 0x11,  0x8f9629ab58d85199},   // movsd xmm0, [rsi + 4]; mov rcx, [rsp]; movsd [rcx + 0x4300], xmm0
        [ONK_AUTH_PAGE]     = {0x1195d300, 0x40,  0xc665849bb9053535},
        [ONK_NODE_STYLE]    = {0xb107d02,  0x7a,  0xfbdeebf5bc4e650e},   // the whole function
        [ONK_WAIT]          = {0x189efe6a, 0x40,  0x8606e28c191b5e47},   // as call_timer's PANEL_WAIT
     },
     .start = {
        [ONK_OVERLAYS] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x78, 0x09, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x978
        [ONK_AUTH_PAGE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x38, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x238
        [ONK_WAIT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp, r15, r14, rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
     }},
    {"2.0.102204",
     .fn = {
        [ONK_OVERLAYS]      = {0x11d6695e, 0x40,  0x418829492f88fd55},
        [ONK_DIV_NEW]       = {0x16724d20, 0x40,  0x1b924889bd0f4e09},
        [ONK_DIV_INTO_ANY]  = {0x165025f0, 0x40,  0x792f79cac22cc95d},
        [ONK_CHILDREN_PUSH] = {0x165c55a0, 0x40,  0x5efcd8ff4eda605d},
        [ONK_RUST_ALLOC]    = {0xfdea7c6,  0x40,  0xcfadda9f189402e3},
        [ONK_RUST_DEALLOC]  = {0xfdea825,  0x2d,  0xaa74eb0aca2d7d99},   // the whole function
        [ONK_DIV_FLEX]      = {0x16769aa0, 0x40,  0xa393f23a3493e445},
        [ONK_STYLE_DEBUG]   = {0x16752130, 0xab0, 0xa5b7d1799c82c9d4},   // the whole function
        [ONK_APP_NOTIFY]    = {0x166abf00, 0x40,  0x26239ce9b9833bed},
        [ONK_MOUSE]         = {0x166e0292, 0x11,  0x8f9629ab58d85199},   // movsd xmm0, [rsi + 4]; mov rcx, [rsp]; movsd [rcx + 0x4300], xmm0
        [ONK_AUTH_PAGE]     = {0x11963640, 0x40,  0x1643ec55e52bd45a},
        [ONK_NODE_STYLE]    = {0xb109cc2,  0x7a,  0x57b2ca4ab89491df},   // the whole function
        [ONK_WAIT]          = {0x189f94aa, 0x40,  0xad12dfb8e3576917},   // as call_timer's PANEL_WAIT
     },
     .start = {
        [ONK_OVERLAYS] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x78, 0x09, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x978
        [ONK_AUTH_PAGE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x38, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x238
        [ONK_WAIT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp, r15, r14, rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [ONK_OVERLAYS]      = {0x89e80df,  0x40,  0x9bb0155d1f2a8a5c},
        [ONK_DIV_NEW]       = {0xcfd50a0,  0x40,  0x690bb66ef742e316},
        [ONK_DIV_INTO_ANY]  = {0xce9e1f0,  0x40,  0x9f04fc745f61021b},
        [ONK_CHILDREN_PUSH] = {0xcf394b0,  0x40,  0x7e69a9ac728349a3},
        [ONK_RUST_ALLOC]    = {0x69901c0,  0x40,  0xdd3bacda7b0421d1},
        [ONK_RUST_DEALLOC]  = {0x6990220,  0x40,  0x11f49a13cc7549c7},
        [ONK_DIV_FLEX]      = {0xcffd720,  0x40,  0xdf49cea621af69cd},
        [ONK_STYLE_DEBUG]   = {0xcfefa00,  0xb69, 0xe6d2a37fdbc22747},   // the whole function
        [ONK_APP_NOTIFY]    = {0xb929330,  0x40,  0x8e002300204e6eb8},
        [ONK_MOUSE]         = {0xb95c94b,  0xe,   0xbc8b4d73b2357f95},   // movq xmm0, [r11 + 4]; movq [rdi + 0x42e0], xmm0
        [ONK_AUTH_PAGE]     = {0x866a040,  0x40,  0xb4414a423dac358b},
        [ONK_NODE_STYLE]    = {0x7947d3f,  0x7d,  0x3ae37d0a47d64b44},   // the whole function
     },
     .start = {
        [ONK_OVERLAYS] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x48, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xa48
        [ONK_AUTH_PAGE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x78, 0x02, 0x00, 0x00),   // push rbp, r15, r14, rsi, rdi, rbx; sub rsp, 0x278
     }},
    {"2.0.102170",
     .fn = {
        [ONK_OVERLAYS]      = {0x89e80df,  0x40,  0x9bb0155d1f2a8a5c},
        [ONK_DIV_NEW]       = {0xcfd6e10,  0x40,  0xfe8912e3a5fcc855},
        [ONK_DIV_INTO_ANY]  = {0xce9ff60,  0x40,  0x58adea3311d657ed},
        [ONK_CHILDREN_PUSH] = {0xcf3b220,  0x40,  0x7e69a9ac728349a3},
        [ONK_RUST_ALLOC]    = {0x69901c0,  0x40,  0xaa833bbcb3650326},
        [ONK_RUST_DEALLOC]  = {0x6990220,  0x40,  0xe683296a838c7a67},
        [ONK_DIV_FLEX]      = {0xcfff490,  0x40,  0xdf49cea621af69cd},
        [ONK_STYLE_DEBUG]   = {0xcff1770,  0xb69, 0xd468e4f7265dcfe5},   // the whole function
        [ONK_APP_NOTIFY]    = {0xb929330,  0x40,  0x8e002300204e6eb8},
        [ONK_MOUSE]         = {0xb95c94b,  0xe,   0xbc8b4d73b2357f95},   // movq xmm0, [r11 + 4]; movq [rdi + 0x42e0], xmm0
        [ONK_AUTH_PAGE]     = {0x866a040,  0x40,  0xb4414a423dac358b},
        [ONK_NODE_STYLE]    = {0x7947d3f,  0x7d,  0xd9200f3f07180cbc},   // the whole function
     },
     .start = {
        [ONK_OVERLAYS] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x48, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xa48
        [ONK_AUTH_PAGE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x78, 0x02, 0x00, 0x00),   // push rbp, r15, r14, rsi, rdi, rbx; sub rsp, 0x278
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [ONK_OVERLAYS]      = {0x106faaa9c, 0x40,  0x5751312807ff122c},
        [ONK_DIV_NEW]       = {0x10ab67214, 0x150, 0xc28c3c2b97b86837},
        [ONK_DIV_INTO_ANY]  = {0x10aa696f4, 0x40,  0xa76d47ec193076ed},
        [ONK_CHILDREN_PUSH] = {0x10aae4288, 0x40,  0x32f4104fabdccfa0},
        [ONK_RUST_ALLOC]    = {0x105063058, 0x70,  0xd33211794d888c6c},   // the whole function
        [ONK_RUST_DEALLOC]  = {0x1050630c8, 0x4c,  0xecded33f6dbd295c},   // the whole function
        [ONK_DIV_FLEX]      = {0x10ab831f0, 0x68,  0x510918837348869d},
        [ONK_STYLE_DEBUG]   = {0x10aa3e2fc, 0xa20, 0x775777af65181cea},   // the whole function
        [ONK_APP_NOTIFY]    = {0x10a9e8e0c, 0x40,  0x52321b65838ca427},
        [ONK_MOUSE]         = {0x10aa02a68, 0x8,   0xdf909a5f25f7ab58},   // ldur d0, [x28, #4]; str d0, [x21, #0x42e0]
        [ONK_AUTH_PAGE]     = {0x106ce61e4, 0x40,  0xc6319ac2ca48c573},
        [ONK_NODE_STYLE]    = {0x105e987a0, 0x9c,  0x8de5ce92f50e181c},   // the whole function
     },
     .start = {
        [ONK_OVERLAYS] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [ONK_AUTH_PAGE] = START(A64(0xa9bb6ffc), A64(0xa9015ff8), A64(0xa90257f6), A64(0xa9034ff4)),   // stp x28, x27, [sp, #-0x50]!; stp x24, x23 / x22, x21 / x20, x19
     }},
    {"2.0.102170",
     .fn = {
        [ONK_OVERLAYS]      = {0x106faaa9c, 0x40,  0x5751312807ff122c},
        [ONK_DIV_NEW]       = {0x10ab67214, 0x150, 0xe7c57fc5e1ceaece},
        [ONK_DIV_INTO_ANY]  = {0x10aa696f4, 0x40,  0x48fbfd1dbe0d028d},
        [ONK_CHILDREN_PUSH] = {0x10aae4288, 0x40,  0x32f4104fabdccfa0},
        [ONK_RUST_ALLOC]    = {0x105063058, 0x70,  0x4b093a0992eee73d},   // the whole function
        [ONK_RUST_DEALLOC]  = {0x1050630c8, 0x4c,  0x7679fd45eb4f62b3},   // the whole function
        [ONK_DIV_FLEX]      = {0x10ab831f0, 0x68,  0x510918837348869d},
        [ONK_STYLE_DEBUG]   = {0x10aa3e2fc, 0xa20, 0xf579aacef6e596c8},   // the whole function
        [ONK_APP_NOTIFY]    = {0x10a9e8e0c, 0x40,  0x52321b65838ca427},
        [ONK_MOUSE]         = {0x10aa02a68, 0x8,   0xdf909a5f25f7ab58},   // ldur d0, [x28, #4]; str d0, [x21, #0x42e0]
        [ONK_AUTH_PAGE]     = {0x106ce61e4, 0x40,  0x18f07de592704df3},
        [ONK_NODE_STYLE]    = {0x105e987a0, 0x9c,  0xbd1174aff46e6498},   // the whole function
     },
     .start = {
        [ONK_OVERLAYS] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [ONK_AUTH_PAGE] = START(A64(0xa9bb6ffc), A64(0xa9015ff8), A64(0xa90257f6), A64(0xa9034ff4)),   // stp x28, x27, [sp, #-0x50]!; stp x24, x23 / x22, x21 / x20, x19
     }},
#endif
    {0},
};
