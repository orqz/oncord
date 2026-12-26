// SPDX-License-Identifier: GPL-3.0-or-later
// GifPaste: the GIF picker's send, and Phoenix's way of typing into the message box (composer.h).
// Which function sends a picked GIF came from Sunbird's and phoecord's locators (facts only).

// GP_SEND  <ChatPaneView as PanePickers>::chat_send_gif_link(pane, a, link: &String, c, d, e, cx:
//          &mut Context), nothing returned. The one caller of the entity update that runs the async
//          block of that name (the block's poll loads it). The App is the first word of the
//          Context.
// GP_DROP_GIF, GP_DROP_TEXT  the drops the send ends with, for when it's skipped: the fifth
//                            argument goes to GIF, the fourth to TEXT unless its first word is -1
//                            (None), the link to TEXT. The rest is borrowed.

// composer.h's rows:
// GP_UPDATE       gpui's entity update, what the send calls first
// GP_NAME (data)  the type name it gets
// GP_VTABLE (data)  the vtable it gets: the first three words here, the call slot (+0x20) before
//                   each use
// GP_INSERT       the function in that slot; calls RichTextState::insert_text(state, ptr, len, &cx)
// GP_EDITOR (data)  `lea reg, [pane + off]` right before that update: the message box's offset in
//                   ChatPaneView

enum { GP_SEND, GP_UPDATE, GP_INSERT, GP_DROP_GIF, GP_DROP_TEXT, GP_NFN };
enum { GP_NAME, GP_VTABLE, GP_EDITOR, GP_NDATA };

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
        [GP_VTABLE] = {0x1ad636e8, 0x18, 0xf1ce125072bc1815},   // {no drop, 0x18, 8}
        [GP_EDITOR] = {0xea3f10a, 0x7, 0x1a373e12caf1bef9},   // lea rsi, [rdi + 0x1a90], in GifPaste's GP_SEND
     }},
    {"2.0.102170",
     .fn = {
        [GP_SEND]   = {0xea3f419,  0x40, 0x685e6cf710be3980},
        [GP_UPDATE] = {0x16698340, 0x40, 0xafb5391bc6db0a93},
        [GP_INSERT] = {0xe845cbf,  0xcb, 0xb1f215dd76276ada},   // whole
        [GP_DROP_GIF]  = {0xe6a6c50, 0x68, 0xe3cb409536115073},   // whole
        [GP_DROP_TEXT] = {0xe669ba1, 0x37, 0xebc4c6c31f9bc11a},   // whole
     },
     .start = {
        [GP_SEND] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x03, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x3d8
     },
     .data = {
        [GP_NAME] = {0x1980e42, 0x36, 0x7567670630a6b87b},
        [GP_VTABLE] = {0x1ad63be8, 0x18, 0xf1ce125072bc1815},   // {no drop, 0x18, 8}
        [GP_EDITOR] = {0xea3f44a, 0x7, 0x1a373e12caf1bef9},   // lea rsi, [rdi + 0x1a90], in GifPaste's GP_SEND
     }},
    {"2.0.102204",
     .fn = {
        [GP_SEND]   = {0xea413d9,  0x40, 0x685e6cf710be3980},
        [GP_UPDATE] = {0x166a1980, 0x40, 0xafb5391bc6db0a93},
        [GP_INSERT] = {0xe847c7f,  0xcb, 0xd683854e7d2e131e},   // whole
        [GP_DROP_GIF]  = {0xe6a8c10, 0x68, 0x924a3f16e32a2b2e},   // whole
        [GP_DROP_TEXT] = {0xe66bb61, 0x37, 0xa99867f5559ca13e},   // whole
     },
     .start = {
        [GP_SEND] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x03, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x3d8
     },
     .data = {
        [GP_NAME] = {0x1981722, 0x36, 0x7567670630a6b87b},
        [GP_VTABLE] = {0x1ad6c728, 0x18, 0xf1ce125072bc1815},   // {no drop, 0x18, 8}
        [GP_EDITOR] = {0xea4140a, 0x7, 0x1a373e12caf1bef9},   // lea rsi, [rdi + 0x1a90], in GifPaste's GP_SEND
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
        [GP_VTABLE] = {0x14914df0, 0x18, 0xf1ce125072bc1815},   // {no drop, 0x18, 8}
        [GP_EDITOR] = {0x615face, 0x7, 0x23b66ef999b75df7},   // lea rdx, [rcx + 0x1aa8], in GifPaste's GP_SEND
     }},
    {"2.0.102170",
     .fn = {
        [GP_SEND]   = {0x615fa86, 0x40, 0x48af030fe8e3f844},
        [GP_UPDATE] = {0xb927da0, 0x40, 0x101f433678753118},
        [GP_INSERT] = {0x5fc2ed0, 0xba, 0x94391be3d8658a8a},    // whole
        [GP_DROP_GIF]  = {0x2e75d82, 0x47, 0xffff1b892a48406a},   // whole
        [GP_DROP_TEXT] = {0x1160,    0x2a, 0x725f98dbffc4a344},   // whole
     },
     .start = {
        [GP_SEND] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x04, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; sub rsp, 0x408
     },
     .data = {
        [GP_NAME] = {0x1490456b, 0x36, 0x7567670630a6b87b},
        [GP_VTABLE] = {0x14919e00, 0x18, 0xf1ce125072bc1815},   // {no drop, 0x18, 8}
        [GP_EDITOR] = {0x615face, 0x7, 0x23b66ef999b75df7},   // lea rdx, [rcx + 0x1aa8], in GifPaste's GP_SEND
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
        [GP_VTABLE] = {0x119f6b090, 0x18, 0xf1ce125072bc1815},   // {no drop, 0x18, 8}
        [GP_EDITOR] = {0x103c85270, 0x4, 0x99ba7ac0c8704f60},   // mov w8, #0x1a80, in GifPaste's GP_SEND
     }},
    {"2.0.102170",
     .fn = {
        [GP_SEND]   = {0x103c8522c, 0x40,  0x6d08b88bf326a0a9},
        [GP_UPDATE] = {0x10a9e7b14, 0x40,  0xf4bdfa98f210468a},
        [GP_INSERT] = {0x103b71aac, 0x100, 0xf37118b8dfc078e9},  // whole
        [GP_DROP_GIF]  = {0x103aab300, 0x84, 0x3d45622b210a68ca}, // whole
        [GP_DROP_TEXT] = {0x103a7bdb8, 0x3c, 0x1358eb1d0d5fe3d1}, // whole
     },
     .start = {
        [GP_SEND] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25, [sp, #0x10]; stp x24, x23, [sp, #0x20]; stp x22, x21, [sp, #0x30]
     },
     .data = {
        [GP_NAME] = {0x110cc32a6, 0x36, 0x7567670630a6b87b},
        [GP_VTABLE] = {0x119f6b090, 0x18, 0xf1ce125072bc1815},   // {no drop, 0x18, 8}
        [GP_EDITOR] = {0x103c85270, 0x4, 0x99ba7ac0c8704f60},   // mov w8, #0x1a80, in GifPaste's GP_SEND
     }},
#endif
    {0},
};
