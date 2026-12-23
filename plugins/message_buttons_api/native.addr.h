// SPDX-License-Identifier: GPL-3.0-or-later
// MessageButtonsAPI: chat_pane.h's rows (message_click_actions/native.addr.h says how each was
// found), the node functions of hide_media, and message_bar.h's own:

// MB_FIRST   the first of the steps CP_TOOLBAR calls in a row, each step(node, &shown, &&ctx): the one
//            that loads "ADD_REACTION" and "react"
// MB_BUTTON  what each step calls to make its button; it loads "bar-slot-{}-{}" and builds the click's
//            message, {0xab, 0x800000000000003e, message id, kind}
// MB_CLICK   the one user of the type name "...ui::message_row::MessagesMsg" that is only a cast
// MB_TAKE    and MB_TAKE2: its two callers that take (window, app, handler, click) themselves; the
//            others are what those two leave for later
// MB_UNDER   called by CP_ROW twice, once per display mode, right after the reactions. Reads the
//            message id at row+0x1f8 and builds {0x8000000000000042, id}
// MB_BOUNDS  GAT_BOUNDS of game_activity_toggle/native.addr.h: proves RD_BOUNDS_AT
// MB_ITALIC  the first call on the text node of "MESSAGE_FORWARDED" (sets the text style's +0xcc to
//            1); that label's colour is the u32 at colours+0xd38

#include "../../preload/native/message_bar.h"

static const struct native_build MB_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [CP_DISPATCH] = {0x166d5ee0, 0x40, 0x66af24e7f5dda34f},
        [CP_DROP]     = {0x165294d0, 0x40, 0xef959b72e1abce6e},
        [CP_ROW]      = {0x11331662, 0x40, 0xefd0a59cf2ca2f96},
        [CP_TOOLBAR]  = {0x111ab48f, 0x40, 0x40bf455e6c6e4396},
        [CP_REPLY]    = {0xe5ee5a5,  0x40, 0xc7e034e47f2fbeb2},
        [CP_EDIT]     = {0xe5ee465,  0x40, 0xfa366218bcc8c38f},
        [CP_ERR_DROP] = {0x169e803d, 0x40, 0x2b00c2f7163d2d5c},
        [MB_FIRST] = {0x1120dd5a, 0x40, 0x307c7379f4e7b410},
        [MB_BUTTON] = {0x11237fce, 0x40, 0xbce998b60ba7643a},
        [MB_TAKE] = {0xb7267a0, 0x40, 0xd9f117f9b268ac1e},
        [MB_TAKE2] = {0xeb4a108, 0x40, 0xdcedc98ac02841d6},
        [MB_CLICK] = {0x11101b7c, 0x40, 0x1eb73c0c8e9e8bc1},
        [MB_UNDER] = {0x11213f7d, 0x40, 0x9a44599beb9d7805},
        [MB_ITALIC] = {0x12be855e, 0x40, 0xab416e76f6e6994b},
        [MB_NODE_NEW] = {0x14fedf60, 0x40, 0xa73426692cefa81d},
        [MB_NODE_ADD] = {0x10946cc5, 0x40, 0x6580787bf9793818},
        [MB_TEXT_SET] = {0x1094708a, 0x40, 0x3f97a8198c2b950d},
        [MB_TEXT_HSLA] = {0x13f9a722, 0x40, 0x9b075d1c2d9b4743},
        [MB_BOUNDS] = {0x16710966, 0x11, 0xcf78b0b8b3963f8a},   // movups [r12 + 0x2c08], xmm0; mov [r12 + 0x2c18], r10
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x08, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x8c8
        [CP_ROW]      = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x68, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xa68
        [CP_TOOLBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xd8
        [MB_FIRST] = START(0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x58, 0x48, 0x89, 0xfb, 0x80, 0x3e, 0x01),   // push r14; push rbx; sub rsp, 0x58; mov rbx, rdi; cmp byte ptr [rsi], 1 (then a jump: hook_branch)
        [MB_TAKE] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x10, 0x49, 0x89, 0xcf),   // push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x10; mov r15, rcx
        [MB_TAKE2] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x10, 0x49, 0x89, 0xcf),   // push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x10; mov r15, rcx
        [MB_UNDER] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x88, 0x00, 0x00, 0x00),   // push r15; push r14; push r12; push rbx; sub rsp, 0x88
     },
     .data = {
        [CP_PANE_TYPE] = {0x174df70, 0x10, 0xbbc09f99db8c3f2a},   // TypeId of ChatPaneView
        [CP_ROW_TYPE]  = {0x177b240, 0x10, 0xa91d91eb91c61e63},   // TypeId of MessageRow's props
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [CP_DISPATCH] = {0xb95c030, 0x40, 0xea5340faebb9b7f5},
        [CP_DROP]     = {0xb858cd0, 0x40, 0x45a482f6e6f5dbbd},
        [CP_ROW]      = {0x7f7c7cd, 0x40, 0x7783a3a1c2974b49},
        [CP_TOOLBAR]  = {0x7dd6d1f, 0x40, 0x7b11b0890f48a24a},
        [CP_REPLY]    = {0x5e4dbd0, 0x40, 0x5624745a4ab100b0},
        [CP_EDIT]     = {0x5e4da66, 0x40, 0x01cde38c6e28bcc3},
        [CP_ERR_DROP] = {0xdce5dd8, 0x40, 0x60ee588b63f9a9e1},
        [MB_FIRST] = {0x7e659aa, 0x40, 0xbdb5f6d746168721},
        [MB_BUTTON] = {0x7e998eb, 0x40, 0xcc7bd7ba53f7b795},
        [MB_TAKE] = {0xd12982, 0x40, 0x778d25d41efb1f6c},
        [MB_TAKE2] = {0xdf1d9c4, 0x40, 0x4c5ff2143ad7cc4c},
        [MB_CLICK] = {0x7d5e66c, 0x40, 0xc16ce4feaa1826b4},
        [MB_UNDER] = {0x7e6f947, 0x40, 0x99bb09166754605a},
        [MB_ITALIC] = {0xe786803, 0x40, 0x8b9d7b13f4a966bf},
        [MB_NODE_NEW] = {0xaf97d60, 0x40, 0x3bc2fe7ee96c7dc8},
        [MB_NODE_ADD] = {0x7726ae9, 0x40, 0x5e4bbf6f98442a78},
        [MB_TEXT_SET] = {0x772706e, 0x40, 0x7ef169944164316e},
        [MB_TEXT_HSLA] = {0xa0600fb, 0x40, 0xb9f81fb719d00734},
        [MB_BOUNDS] = {0xb9901b2, 0xf, 0x80f3ac0d22b99f94},   // movups [r13 + 0x2c08], xmm0; mov [r13 + 0x2c18], rsi
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x38, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xa38
        [CP_ROW]      = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x78, 0x0b, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xb78
        [CP_TOOLBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x01, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x108
        [MB_FIRST] = START(0x55, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x00, 0x00, 0x00, 0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push rbp; push rsi; push rdi; push rbx; sub rsp, 0xa8; lea rbp, [rsp + 0x80]
        [MB_TAKE] = START(0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x30, 0x4c, 0x89, 0xcb),   // push r15; push r14; push rsi; push rdi; push rbx; sub rsp, 0x30; mov rbx, r9
        [MB_TAKE2] = START(0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x30, 0x4c, 0x89, 0xcb),   // push r15; push r14; push rsi; push rdi; push rbx; sub rsp, 0x30; mov rbx, r9
        [MB_UNDER] = START(0x55, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xd0, 0x00, 0x00, 0x00, 0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push rbp; push r14; push rsi; push rdi; push rbx; sub rsp, 0xd0; lea rbp, [rsp + 0x80]
     },
     .data = {
        [CP_PANE_TYPE] = {0x14368b60, 0x10, 0xbbc09f99db8c3f2a},  // TypeId of ChatPaneView
        [CP_ROW_TYPE]  = {0x17142a40, 0x10, 0xa91d91eb91c61e63},  // TypeId of MessageRow's props
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [CP_DISPATCH] = {0x10aa02080, 0x40, 0xc1b8bafd3d06b859},
        [CP_DROP]     = {0x10a961680, 0x40, 0x925f7891ef0e5f5f},
        [CP_ROW]      = {0x10674fd74, 0x40, 0x49eb5c77f1f51ac8},
        [CP_TOOLBAR]  = {0x10661f244, 0x40, 0x38db78f5182c94c2},
        [CP_REPLY]    = {0x103a3bd04, 0x40, 0x270e3aa4e8bee66f},
        [CP_EDIT]     = {0x103a3bbd8, 0x40, 0xe938c786602ad4f1},
        [CP_ERR_DROP] = {0x10adbe438, 0x40, 0xee9c66cfd524de41},
        [MB_FIRST] = {0x106694d20, 0x40, 0x4abdc5374977c8b3},
        [MB_BUTTON] = {0x1066b969c, 0x40, 0x94847ea83c3a837c},
        [MB_TAKE] = {0x1009e94dc, 0x40, 0xc4ccd99b76113da6},
        [MB_TAKE2] = {0x103d23270, 0x40, 0xfabfcd79ff73431c},
        [MB_CLICK] = {0x1065e0f10, 0x40, 0xc04fc4483f9037a8},
        [MB_UNDER] = {0x10669a98c, 0x40, 0x87fcb19c0a55b025},
        [MB_ITALIC] = {0x107f7a6d8, 0x40, 0x0c57d6516ff40c86},
        [MB_NODE_NEW] = {0x109cec8a0, 0x40, 0x111ed971e538fa15},
        [MB_NODE_ADD] = {0x105d39c08, 0x40, 0xc912413243726f0f},
        [MB_TEXT_SET] = {0x1054f3fe4, 0x40, 0x9f74ed5e191cafef},
        [MB_TEXT_HSLA] = {0x1091cff18, 0x40, 0xff4fe06110012841},
        [MB_BOUNDS] = {0x10aa1d010, 0xc, 0x28715139d7364f73},   // mov w12, #0x2c08; str q0, [x20, x12]; str x15, [x20, #0x2c18]
     },
     .start = {
        [CP_DISPATCH] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [CP_ROW]      = START(A64(0x6db82beb), A64(0x6d0123e9), A64(0xa9026ffc), A64(0xa90367fa)),   // stp d11, d10, [sp, #-0x80]!; stp d9, d8; stp x28, x27 / x26, x25
        [CP_TOOLBAR]  = START(A64(0xd10483ff), A64(0xa90d6ffc), A64(0xa90e5ff8), A64(0xa90f57f6)),   // sub sp, sp, #0x120; stp x28, x27 / x24, x23 / x22, x21
        [MB_FIRST] = START(A64(0xd10203ff), A64(0xa90557f6), A64(0xa9064ff4), A64(0xa9077bfd)),   // sub sp, sp, #0x80; stp x22, x21, [sp, #0x50]; stp x20, x19, [sp, #0x60]; stp x29, x30, [sp, #0x70]
        [MB_TAKE] = START(A64(0xd10143ff), A64(0xa9015ff8), A64(0xa90257f6), A64(0xa9034ff4)),   // sub sp, sp, #0x50; stp x24, x23, [sp, #0x10]; stp x22, x21, [sp, #0x20]; stp x20, x19, [sp, #0x30]
        [MB_TAKE2] = START(A64(0xd10143ff), A64(0xa9015ff8), A64(0xa90257f6), A64(0xa9034ff4)),   // sub sp, sp, #0x50; stp x24, x23, [sp, #0x10]; stp x22, x21, [sp, #0x20]; stp x20, x19, [sp, #0x30]
        [MB_UNDER] = START(A64(0xd10303ff), A64(0xa90957f6), A64(0xa90a4ff4), A64(0xa90b7bfd)),   // sub sp, sp, #0xc0; stp x22, x21, [sp, #0x90]; stp x20, x19, [sp, #0xa0]; stp x29, x30, [sp, #0xb0]
     },
     .data = {
        [CP_PANE_TYPE] = {0x110cb4190, 0x10, 0xbbc09f99db8c3f2a}, // TypeId of ChatPaneView
        [CP_ROW_TYPE]  = {0x1134de350, 0x10, 0xa91d91eb91c61e63}, // TypeId of MessageRow's props
     }},
#endif
    {0},
};
