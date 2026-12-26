// SPDX-License-Identifier: GPL-3.0-or-later
// InAppNotices: what the banners are built from. Which functions to look for came from Sunbird's
// notices (facts only).

// OVERLAYS       (sret Vec<AnyElement>, ?, ?, scope: u8, window, cx: &Context<Workspace>), scope
//                0xff for the main window: the one function that loads "overlay-dialog" and calls
//                the loader of "nav-overlay-popout-layer"
// DIV_NEW, DIV_INTO_ANY, CHILDREN_PUSH, RUST_ALLOC  as in oncord's own table
// RUST_DEALLOC   __rust_dealloc(ptr, size, align), right after __rust_alloc
// DIV_FLEX       Div::flex. Its bytes pin two offsets: the boxed Interactivity at div + 8, the
//                boxed StyleRefinement at +0x448 there.

// STYLE_DEBUG, TEXT_DEBUG  StyleRefinement's and TextStyleRefinement's Debug, which load each
//                          field's name next to its offset (tools/re/debug_fields.py prints them;
//                          the IAN_S_* offsets in native.c). Whole, so a layout change turns the
//                          banners off.
// TEXT_NEW       Mana's text: (out[0x328], style: u16, &SharedString, &Location), a StyleRefinement
//                at +0x10, the style at +0x320. The settings' "phoenix-upload-logs" row calls it.
// TEXT_INTO_ANY  Text::into_any_element(out, &text), what many of its call sites call next
// APP_NOTIFY     App::notify(app, entity id)

// AUTH_PAGE      (theme state, flag, &args) -> its root node: the one function loading
//                "auth-backdrop" and "auth/welcome-background.svg" that calls the builder loading
//                "auth-box-content" (another screen's copy doesn't)
// NODE_STYLE     (&node) -> the node's StyleRefinement, made unique (Rc::make_mut): what every node
//                setter calls first

enum {
    IAN_OVERLAYS, IAN_DIV_NEW, IAN_DIV_INTO_ANY, IAN_CHILDREN_PUSH, IAN_RUST_ALLOC,
    IAN_RUST_DEALLOC, IAN_DIV_FLEX, IAN_TEXT_NEW, IAN_TEXT_INTO_ANY, IAN_STYLE_DEBUG,
    IAN_TEXT_DEBUG, IAN_NFN,
    // optional: without them the banners show in fixed colours, and go at Phoenix's next frame
    IAN_APP_NOTIFY = IAN_NFN, IAN_THEME,
    // optional: banners on the sign-in screen too
    IAN_AUTH_PAGE, IAN_NODE_STYLE,
    // Linux only: Poller::wait for redraw.h's tick, the same entry as panel.h's PANEL_WAIT
    IAN_WAIT,
    // macOS only: the text-node setters, which oncord's own table has on Linux and Windows
    IAN_NTEXT_STYLE = IAN_WAIT, IAN_NTEXT_COLOR, IAN_NTEXT_SET,
};
enum { IAN_NDATA };

static const struct native_build IAN_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [IAN_OVERLAYS]      = {0x11d602de, 0x40,  0x418829492f88fd55},
        [IAN_DIV_NEW]       = {0x1671b3a0, 0x40,  0x1b924889bd0f4e09},
        [IAN_DIV_INTO_ANY]  = {0x164f8c70, 0x40,  0x792f79cac22cc95d},
        [IAN_CHILDREN_PUSH] = {0x165bbc20, 0x40,  0x5efcd8ff4eda605d},
        [IAN_RUST_ALLOC]    = {0xfde4146,  0x40,  0xaa0f0ddb7c2101ca},
        [IAN_RUST_DEALLOC]  = {0xfde41a5,  0x2d,  0x2f57e32cd23f58e5},   // the whole function
        [IAN_DIV_FLEX]      = {0x16760120, 0x40,  0x3911233cffb23cf7},
        [IAN_TEXT_NEW]      = {0x152490c0, 0x180, 0x55590f5f35e99e17},   // the whole function
        [IAN_TEXT_INTO_ANY] = {0x1571af90, 0x40,  0x087550e31632ce8c},
        [IAN_STYLE_DEBUG]   = {0x167487b0, 0xab0, 0xa264eeeee4e02ccc},   // the whole function
        [IAN_TEXT_DEBUG]    = {0x16731a90, 0x3e0, 0xef64f6dfb70aa03a},   // the whole function
        [IAN_APP_NOTIFY]    = {0x166a2580, 0x40,  0xcdcc3d5dd8ee6ac9},
        [IAN_THEME]         = {0x155a4600, 0x40,  0x8fc9f4295fcd0ee7},
        [IAN_AUTH_PAGE]     = {0x1195cfc0, 0x40,  0x30bc3557bb49e0d3},
        [IAN_NODE_STYLE]    = {0xb1079c2,  0x7a,  0x0cbba21df3cd5971},   // the whole function
        [IAN_WAIT]          = {0x189ef94a, 0x40,  0x7f5fe6232d446847},   // as call_timer/native.addr.h's PANEL_WAIT
     },
     .start = {
        [IAN_OVERLAYS] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x78, 0x09, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x978
        [IAN_AUTH_PAGE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x38, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x238
        [IAN_WAIT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp, r15, r14, rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
     }},
    {"2.0.102170",
     .fn = {
        [IAN_OVERLAYS]      = {0x11d6061e, 0x40,  0x418829492f88fd55},
        [IAN_DIV_NEW]       = {0x1671b6e0, 0x40,  0x1b924889bd0f4e09},
        [IAN_DIV_INTO_ANY]  = {0x164f8fb0, 0x40,  0x792f79cac22cc95d},
        [IAN_CHILDREN_PUSH] = {0x165bbf60, 0x40,  0x5efcd8ff4eda605d},
        [IAN_RUST_ALLOC]    = {0xfde4486,  0x40,  0xccd45e204307697f},
        [IAN_RUST_DEALLOC]  = {0xfde44e5,  0x2d,  0x72c977ff183f9949},   // the whole function
        [IAN_DIV_FLEX]      = {0x16760460, 0x40,  0xda61070049169708},
        [IAN_TEXT_NEW]      = {0x15249400, 0x180, 0xcb8e6179f3f22366},   // the whole function
        [IAN_TEXT_INTO_ANY] = {0x1571b2d0, 0x40,  0x1d5fb18c6034bbfe},
        [IAN_STYLE_DEBUG]   = {0x16748af0, 0xab0, 0xd058a45804870bfa},   // the whole function
        [IAN_TEXT_DEBUG]    = {0x16731dd0, 0x3e0, 0xd376649656deca7f},   // the whole function
        [IAN_APP_NOTIFY]    = {0x166a28c0, 0x40,  0x4baa27acc4c3e513},
        [IAN_THEME]         = {0x155a4940, 0x40,  0xcb6af36edca8fdf5},
        [IAN_AUTH_PAGE]     = {0x1195d300, 0x40,  0xc665849bb9053535},
        [IAN_NODE_STYLE]    = {0xb107d02,  0x7a,  0xfbdeebf5bc4e650e},   // the whole function
        [IAN_WAIT]          = {0x189efe6a, 0x40,  0x8606e28c191b5e47},   // as call_timer/native.addr.h's PANEL_WAIT
     },
     .start = {
        [IAN_OVERLAYS] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x78, 0x09, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x978
        [IAN_AUTH_PAGE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x38, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x238
        [IAN_WAIT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp, r15, r14, rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
     }},
    {"2.0.102204",
     .fn = {
        [IAN_OVERLAYS]      = {0x11d6695e, 0x40,  0x418829492f88fd55},
        [IAN_DIV_NEW]       = {0x16724d20, 0x40,  0x1b924889bd0f4e09},
        [IAN_DIV_INTO_ANY]  = {0x165025f0, 0x40,  0x792f79cac22cc95d},
        [IAN_CHILDREN_PUSH] = {0x165c55a0, 0x40,  0x5efcd8ff4eda605d},
        [IAN_RUST_ALLOC]    = {0xfdea7c6,  0x40,  0xcfadda9f189402e3},
        [IAN_RUST_DEALLOC]  = {0xfdea825,  0x2d,  0xaa74eb0aca2d7d99},   // the whole function
        [IAN_DIV_FLEX]      = {0x16769aa0, 0x40,  0xa393f23a3493e445},
        [IAN_TEXT_NEW]      = {0x15252a50, 0x180, 0x959ed3a7258fce61},   // the whole function
        [IAN_TEXT_INTO_ANY] = {0x15724920, 0x40,  0xbda7488934f47106},
        [IAN_STYLE_DEBUG]   = {0x16752130, 0xab0, 0xa5b7d1799c82c9d4},   // the whole function
        [IAN_TEXT_DEBUG]    = {0x1673b410, 0x3e0, 0xd0ac6c431ca891cd},   // the whole function
        [IAN_APP_NOTIFY]    = {0x166abf00, 0x40,  0x26239ce9b9833bed},
        [IAN_THEME]         = {0x155adf90, 0x40,  0x464b9174d9959dfc},
        [IAN_AUTH_PAGE]     = {0x11963640, 0x40,  0x1643ec55e52bd45a},
        [IAN_NODE_STYLE]    = {0xb109cc2,  0x7a,  0x57b2ca4ab89491df},   // the whole function
        [IAN_WAIT]          = {0x189f94aa, 0x40,  0xad12dfb8e3576917},   // as call_timer/native.addr.h's PANEL_WAIT
     },
     .start = {
        [IAN_OVERLAYS] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x78, 0x09, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x978
        [IAN_AUTH_PAGE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x38, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x238
        [IAN_WAIT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp, r15, r14, rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [IAN_OVERLAYS]      = {0x89e80df,  0x40,  0x9bb0155d1f2a8a5c},
        [IAN_DIV_NEW]       = {0xcfd50a0,  0x40,  0x690bb66ef742e316},
        [IAN_DIV_INTO_ANY]  = {0xce9e1f0,  0x40,  0x9f04fc745f61021b},
        [IAN_CHILDREN_PUSH] = {0xcf394b0,  0x40,  0x7e69a9ac728349a3},
        [IAN_RUST_ALLOC]    = {0x69901c0,  0x40,  0xdd3bacda7b0421d1},
        [IAN_RUST_DEALLOC]  = {0x6990220,  0x40,  0x11f49a13cc7549c7},
        [IAN_DIV_FLEX]      = {0xcffd720,  0x40,  0xdf49cea621af69cd},
        [IAN_TEXT_NEW]      = {0xb0ee790,  0x159, 0xef9df3ffb8fcd472},   // the whole function
        [IAN_TEXT_INTO_ANY] = {0xb4b53a0,  0x40,  0x9aae3d5c6560257d},
        [IAN_STYLE_DEBUG]   = {0xcfefa00,  0xb69, 0xe6d2a37fdbc22747},   // the whole function
        [IAN_TEXT_DEBUG]    = {0xcfe0970,  0x41c, 0x5708677ee91f8b90},   // the whole function
        [IAN_APP_NOTIFY]    = {0xb929330,  0x40,  0x8e002300204e6eb8},
        [IAN_THEME]         = {0xb6d8f80,  0x40,  0xefc8c75ac6525d97},
        [IAN_AUTH_PAGE]     = {0x866a040,  0x40,  0xb4414a423dac358b},
        [IAN_NODE_STYLE]    = {0x7947d3f,  0x7d,  0x3ae37d0a47d64b44},   // the whole function
     },
     .start = {
        [IAN_AUTH_PAGE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x78, 0x02, 0x00, 0x00),   // push rbp, r15, r14, rsi, rdi, rbx; sub rsp, 0x278
        [IAN_OVERLAYS] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x48, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xa48
     }},
    {"2.0.102170",
     .fn = {
        [IAN_OVERLAYS]      = {0x89e80df,  0x40,  0x9bb0155d1f2a8a5c},
        [IAN_DIV_NEW]       = {0xcfd6e10,  0x40,  0xfe8912e3a5fcc855},
        [IAN_DIV_INTO_ANY]  = {0xce9ff60,  0x40,  0x58adea3311d657ed},
        [IAN_CHILDREN_PUSH] = {0xcf3b220,  0x40,  0x7e69a9ac728349a3},
        [IAN_RUST_ALLOC]    = {0x69901c0,  0x40,  0xaa833bbcb3650326},
        [IAN_RUST_DEALLOC]  = {0x6990220,  0x40,  0xe683296a838c7a67},
        [IAN_DIV_FLEX]      = {0xcfff490,  0x40,  0xdf49cea621af69cd},
        [IAN_TEXT_NEW]      = {0xb0ee790,  0x159, 0x617700eb9decff53},   // the whole function
        [IAN_TEXT_INTO_ANY] = {0xb4b53a0,  0x40,  0xb79bd9113c04f9b5},
        [IAN_STYLE_DEBUG]   = {0xcff1770,  0xb69, 0xd468e4f7265dcfe5},   // the whole function
        [IAN_TEXT_DEBUG]    = {0xcfe26e0,  0x41c, 0xf95632f9cfc82d68},   // the whole function
        [IAN_APP_NOTIFY]    = {0xb929330,  0x40,  0x8e002300204e6eb8},
        [IAN_THEME]         = {0xb6d8f80,  0x40,  0xefc8c75ac6525d97},
        [IAN_AUTH_PAGE]     = {0x866a040,  0x40,  0xb4414a423dac358b},
        [IAN_NODE_STYLE]    = {0x7947d3f,  0x7d,  0xd9200f3f07180cbc},   // the whole function
     },
     .start = {
        [IAN_AUTH_PAGE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x78, 0x02, 0x00, 0x00),   // push rbp, r15, r14, rsi, rdi, rbx; sub rsp, 0x278
        [IAN_OVERLAYS] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x48, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xa48
     }},
#elif NATIVE_MAC
    // Most are in oneko/native.addr.h and macos/native_builds.h. Here only:
    // TEXT_NEW       out in x8, style w0, &text x1, &Location x2; called by 0x105fde974 with style
    //                0xf
    // TEXT_INTO_ANY  out in x8, copies 0x328 bytes
    // TEXT_DEBUG     the one function loading "TextStyleRefinement" (colour at +0x88)
    // NTEXT_*        what the settings title (TITLE_TEXT, 0x105d92c74) calls, in Linux's order:
    //                style (node, w1), colour (node, w1 rgba), then a tail call to the text setter
    //                (node, &text)
    {"2.0.101989",
     .fn = {
        [IAN_OVERLAYS]      = {0x106faaa9c, 0x40,  0x5751312807ff122c},
        [IAN_DIV_NEW]       = {0x10ab67214, 0x150, 0xc28c3c2b97b86837},
        [IAN_DIV_INTO_ANY]  = {0x10aa696f4, 0x40,  0xa76d47ec193076ed},
        [IAN_CHILDREN_PUSH] = {0x10aae4288, 0x40,  0x32f4104fabdccfa0},
        [IAN_RUST_ALLOC]    = {0x105063058, 0x70,  0xd33211794d888c6c},   // the whole function
        [IAN_RUST_DEALLOC]  = {0x1050630c8, 0x4c,  0xecded33f6dbd295c},   // the whole function
        [IAN_DIV_FLEX]      = {0x10ab831f0, 0x68,  0x510918837348869d},
        [IAN_TEXT_NEW]      = {0x109fafbf8, 0x134, 0x544e16941d994b9b},   // the whole function
        [IAN_TEXT_INTO_ANY] = {0x10a2536a4, 0x40,  0x3788fdf466798796},
        [IAN_STYLE_DEBUG]   = {0x10aa3e2fc, 0xa20, 0x775777af65181cea},   // the whole function
        [IAN_TEXT_DEBUG]    = {0x10aa33270, 0x3dc, 0x9dc0a454155beac7},   // the whole function
        [IAN_APP_NOTIFY]    = {0x10a9e8e0c, 0x40,  0x52321b65838ca427},
        [IAN_THEME]         = {0x10a182034, 0x40,  0xb2ee76f4536da967},
        [IAN_AUTH_PAGE]     = {0x106ce61e4, 0x40,  0xc6319ac2ca48c573},
        [IAN_NODE_STYLE]    = {0x105e987a0, 0x9c,  0x8de5ce92f50e181c},   // the whole function
        [IAN_NTEXT_STYLE]   = {0x105eabd60, 0x40,  0x6f86b6bad106c8f8},
        [IAN_NTEXT_COLOR]   = {0x105eabcb0, 0x40,  0x7790f9de78de29fc},
        [IAN_NTEXT_SET]     = {0x105d39fcc, 0x40,  0x9f74ed5e191cafef},
     },
     .start = {
        [IAN_OVERLAYS] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [IAN_AUTH_PAGE] = START(A64(0xa9bb6ffc), A64(0xa9015ff8), A64(0xa90257f6), A64(0xa9034ff4)),   // stp x28, x27, [sp, #-0x50]!; stp x24, x23 / x22, x21 / x20, x19
     }},
    {"2.0.102170",
     .fn = {
        [IAN_OVERLAYS]      = {0x106faaa9c, 0x40,  0x5751312807ff122c},
        [IAN_DIV_NEW]       = {0x10ab67214, 0x150, 0xe7c57fc5e1ceaece},
        [IAN_DIV_INTO_ANY]  = {0x10aa696f4, 0x40,  0x48fbfd1dbe0d028d},
        [IAN_CHILDREN_PUSH] = {0x10aae4288, 0x40,  0x32f4104fabdccfa0},
        [IAN_RUST_ALLOC]    = {0x105063058, 0x70,  0x4b093a0992eee73d},   // the whole function
        [IAN_RUST_DEALLOC]  = {0x1050630c8, 0x4c,  0x7679fd45eb4f62b3},   // the whole function
        [IAN_DIV_FLEX]      = {0x10ab831f0, 0x68,  0x510918837348869d},
        [IAN_TEXT_NEW]      = {0x109fafbf8, 0x134, 0xfe081d1243915a08},   // the whole function
        [IAN_TEXT_INTO_ANY] = {0x10a2536a4, 0x40,  0xb03a143ae556de33},
        [IAN_STYLE_DEBUG]   = {0x10aa3e2fc, 0xa20, 0xf579aacef6e596c8},   // the whole function
        [IAN_TEXT_DEBUG]    = {0x10aa33270, 0x3dc, 0xca3d5aad618c4aa7},   // the whole function
        [IAN_APP_NOTIFY]    = {0x10a9e8e0c, 0x40,  0x52321b65838ca427},
        [IAN_THEME]         = {0x10a182034, 0x40,  0xffabe069c4edc3b7},
        [IAN_AUTH_PAGE]     = {0x106ce61e4, 0x40,  0x18f07de592704df3},
        [IAN_NODE_STYLE]    = {0x105e987a0, 0x9c,  0xbd1174aff46e6498},   // the whole function
        [IAN_NTEXT_STYLE]   = {0x105eabd60, 0x40,  0x6f86b6bad106c8f8},
        [IAN_NTEXT_COLOR]   = {0x105eabcb0, 0x40,  0x7790f9de78de29fc},
        [IAN_NTEXT_SET]     = {0x105d39fcc, 0x40,  0x9f74ed5e191cafef},
     },
     .start = {
        [IAN_OVERLAYS] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [IAN_AUTH_PAGE] = START(A64(0xa9bb6ffc), A64(0xa9015ff8), A64(0xa90257f6), A64(0xa9034ff4)),   // stp x28, x27, [sp, #-0x50]!; stp x24, x23 / x22, x21 / x20, x19
     }},
#endif
    {0},
};
