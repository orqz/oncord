// SPDX-License-Identifier: GPL-3.0-or-later
// QuickReply: chat_pane.h's rows (message_click_actions/native.addr.h says how each was found), two
// for closing the reply and four for what's on screen:

// QR_CANCEL    the reply bar's close handler. The bar's builder (the one loader of
//              "CANCEL_REPLYING_TO" and "reply-close") gets three click listeners from its one
//              caller, each a cx.listener() of the pane's handle and a handler; this is the second
//              one's.
// QR_LISTEN    what that listener runs on a click, slot 4/5 of its Rc vtable: upgrades the handle
//              and updates ChatPaneView with the handler, using only the closure and the app

// QR_PLACE     gpui's "prepaint a view", (out, entity generation, index, _, bounds, ..., window
//              (14th), app): pushes the entity on the window's stack of views (window+0x2e30) and
//              reuses what the view had or draws it
// QR_VIEW      Window::current_view(): the last of that Vec. Never called (it panics on an empty
//              one); its bytes prove the place, which native.c reads.
// QR_ALONE, QR_ALONE_IN  a function and its closure, which draw just one changed view inside a kept
//                        one, at its old place. QR_PLACE called from these isn't a list being laid
//                        out. Found as QR_PLACE's callers: the one used three times by the function
//                        that reads +0x352, +0x518 and +0x618 of the kept view, and the closure in
//                        the vtable it loads.

#include "../../preload/native/chat_pane.h"

enum { QR_LISTEN = CP_NFN, QR_CANCEL, QR_PLACE, QR_VIEW, QR_ALONE, QR_ALONE_IN, QR_NFN };

static const struct native_build QR_BUILDS[] = {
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
        [QR_LISTEN]   = {0xe85f1e3, 0x40, 0x7c8f474433414329},
        [QR_CANCEL]   = {0xeb277f8, 0x40, 0xd1fa137f34a442c5},
        [QR_PLACE]    = {0x166f8400, 0x40, 0x54126f2e2e25e62e},
        [QR_VIEW]     = {0x166d4ae0, 0x1c, 0x4047ff86d3beee3a},
        [QR_ALONE]    = {0x164c8b40, 0x230, 0xc8eb99bfe8017bb7},
        [QR_ALONE_IN] = {0x165c2ac0, 0x240, 0x2a251a3b6bde5c00},
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x08, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x8c8
        [CP_ROW]      = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x68, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xa68
        [CP_TOOLBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xd8
        [QR_PLACE]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x03, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x3c8
     },
     .data = {
        [CP_PANE_TYPE] = {0x174df70, 0x10, 0xbbc09f99db8c3f2a},   // TypeId of ChatPaneView
        [CP_ROW_TYPE]  = {0x177b240, 0x10, 0xa91d91eb91c61e63},   // TypeId of MessageRow's props
     }},
    {"2.0.102170",
     .fn = {
        [CP_DISPATCH] = {0x166d6220, 0x40, 0x66af24e7f5dda34f},
        [CP_DROP]     = {0x16529810, 0x40, 0x82e607918c4c8454},
        [CP_ROW]      = {0x113319a2, 0x40, 0xefd0a59cf2ca2f96},
        [CP_TOOLBAR]  = {0x111ab7cf, 0x40, 0x40bf455e6c6e4396},
        [CP_REPLY]    = {0xe5ee8e5,  0x40, 0x37bdae2b9071a00f},
        [CP_EDIT]     = {0xe5ee7a5,  0x40, 0x5adea5c4b206af15},
        [CP_ERR_DROP] = {0x169e837d, 0x40, 0x0a7f72dd9027b756},
        [QR_LISTEN]   = {0xe85f523, 0x40, 0xcd08c6d912ebc4bf},
        [QR_CANCEL]   = {0xeb27b38, 0x40, 0xdfa20b49cc970bfb},
        [QR_PLACE]    = {0x166f8740, 0x40, 0x54126f2e2e25e62e},
        [QR_VIEW]     = {0x166d4e20, 0x1c, 0x4047ff86d3beee3a},
        [QR_ALONE]    = {0x164c8e80, 0x230, 0xc9bb8266193e5571},
        [QR_ALONE_IN] = {0x165c2e00, 0x240, 0x7f6d3b20c043db02},
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x08, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x8c8
        [CP_ROW]      = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x68, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xa68
        [CP_TOOLBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xd8
        [QR_PLACE]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x03, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x3c8
     },
     .data = {
        [CP_PANE_TYPE] = {0x174e070, 0x10, 0xbbc09f99db8c3f2a},   // TypeId of ChatPaneView
        [CP_ROW_TYPE]  = {0x177b340, 0x10, 0xa91d91eb91c61e63},   // TypeId of MessageRow's props
     }},
    {"2.0.102204",
     .fn = {
        [CP_DISPATCH] = {0x166df860, 0x40, 0x66af24e7f5dda34f},
        [CP_DROP]     = {0x16532e50, 0x40, 0x026628bcee7cba8c},
        [CP_ROW]      = {0x11337ce2, 0x40, 0xefd0a59cf2ca2f96},
        [CP_TOOLBAR]  = {0x111b1b0f, 0x40, 0x40bf455e6c6e4396},
        [CP_REPLY]    = {0xe5f08a5,  0x40, 0x36ac0880e38b8f92},
        [CP_EDIT]     = {0xe5f0765,  0x40, 0x7dafb6cd372f77ef},
        [CP_ERR_DROP] = {0x169f19bd, 0x40, 0x26378cc06370668b},
        [QR_LISTEN]   = {0xe8614e3, 0x40, 0x560d5c2a3fcfd3e5},
        [QR_CANCEL]   = {0xeb29af8, 0x40, 0x9e2298246c5b9f49},
        [QR_PLACE]    = {0x16701d80, 0x40, 0x54126f2e2e25e62e},
        [QR_VIEW]     = {0x166de460, 0x1c, 0x4047ff86d3beee3a},
        [QR_ALONE]    = {0x164d24c0, 0x230, 0x401ab583ddd44cd6},
        [QR_ALONE_IN] = {0x165cc440, 0x240, 0x1ff6198446e2c10f},
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x08, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x8c8
        [CP_ROW]      = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x68, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xa68
        [CP_TOOLBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xd8
        [QR_PLACE]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x03, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x3c8
     },
     .data = {
        [CP_PANE_TYPE] = {0x174e870, 0x10, 0xbbc09f99db8c3f2a},   // TypeId of ChatPaneView
        [CP_ROW_TYPE]  = {0x177bb40, 0x10, 0xa91d91eb91c61e63},   // TypeId of MessageRow's props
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
        [QR_LISTEN]   = {0x6409ca0, 0x40, 0xaaca3c6d1665c034},
        [QR_CANCEL]   = {0x6253ce0, 0x40, 0x9400902e4219ffd8},
        [QR_PLACE]    = {0xb977f70, 0x40, 0xa0e5d19aab64e942},
        [QR_VIEW]     = {0xb95b2a0, 0x24, 0x503022cb43082a6d},
        [QR_ALONE]    = {0xb8160a0, 0x1ee, 0xb76600777e91619a},
        [QR_ALONE_IN] = {0xb888e10, 0x1c3, 0xd458253d5f79fd53},
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x38, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xa38
        [CP_ROW]      = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x78, 0x0b, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xb78
        [CP_TOOLBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x01, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x108
        [QR_PLACE]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x05, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x5c8
     },
     .data = {
        [CP_PANE_TYPE] = {0x14368b60, 0x10, 0xbbc09f99db8c3f2a},  // TypeId of ChatPaneView
        [CP_ROW_TYPE]  = {0x17142a40, 0x10, 0xa91d91eb91c61e63},  // TypeId of MessageRow's props
     }},
    {"2.0.102170",
     .fn = {
        [CP_DISPATCH] = {0xb95c030, 0x40, 0xb20b03219152aa55},
        [CP_DROP]     = {0xb858cd0, 0x40, 0x3ec17e37440949d7},
        [CP_ROW]      = {0x7f7c7cd, 0x40, 0x7783a3a1c2974b49},
        [CP_TOOLBAR]  = {0x7dd6d1f, 0x40, 0x7b11b0890f48a24a},
        [CP_REPLY]    = {0x5e4dbd0, 0x40, 0x5624745a4ab100b0},
        [CP_EDIT]     = {0x5e4da66, 0x40, 0x01cde38c6e28bcc3},
        [CP_ERR_DROP] = {0xdd06af8, 0x40, 0x2c1402a2a08ddd9c},
        [QR_LISTEN]   = {0x6409ca0, 0x40, 0xaaca3c6d1665c034},
        [QR_CANCEL]   = {0x6253ce0, 0x40, 0x9400902e4219ffd8},
        [QR_PLACE]    = {0xb977f70, 0x40, 0xa0e5d19aab64e942},
        [QR_VIEW]     = {0xb95b2a0, 0x24, 0x503022cb43082a6d},
        [QR_ALONE]    = {0xb8160a0, 0x1ee, 0xb0a47dc022c03cda},
        [QR_ALONE_IN] = {0xb888e10, 0x1c3, 0x5f9cb1a1afd1637f},
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x38, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xa38
        [CP_ROW]      = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x78, 0x0b, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xb78
        [CP_TOOLBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x01, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x108
        [QR_PLACE]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x05, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x5c8
     },
     .data = {
        [CP_PANE_TYPE] = {0x1436db70, 0x10, 0xbbc09f99db8c3f2a},  // TypeId of ChatPaneView
        [CP_ROW_TYPE]  = {0x17147a50, 0x10, 0xa91d91eb91c61e63},  // TypeId of MessageRow's props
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
        [QR_LISTEN]   = {0x103b83768, 0x40, 0x3143455aa53139cf},
        [QR_CANCEL]   = {0x103d11c54, 0x40, 0x7c9ddbd7b40fae4c},
        [QR_PLACE]    = {0x10aa15104, 0x40, 0x2ef5cad70d7f8d2e},
        [QR_VIEW]     = {0x10aa0160c, 0x18, 0x2cf2b9f06475a2b9},
        [QR_ALONE]    = {0x10a92ed2c, 0x1c0, 0xbe6ae0fe24496214},
        [QR_ALONE_IN] = {0x10a984b18, 0x1e8, 0xc0de9a83ea627d32},
     },
     .start = {
        [CP_DISPATCH] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [CP_ROW]      = START(A64(0x6db82beb), A64(0x6d0123e9), A64(0xa9026ffc), A64(0xa90367fa)),   // stp d11, d10, [sp, #-0x80]!; stp d9, d8; stp x28, x27 / x26, x25
        [CP_TOOLBAR]  = START(A64(0xd10483ff), A64(0xa90d6ffc), A64(0xa90e5ff8), A64(0xa90f57f6)),   // sub sp, sp, #0x120; stp x28, x27 / x24, x23 / x22, x21
        [QR_PLACE]    = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
     },
     .data = {
        [CP_PANE_TYPE] = {0x110cb4190, 0x10, 0xbbc09f99db8c3f2a}, // TypeId of ChatPaneView
        [CP_ROW_TYPE]  = {0x1134de350, 0x10, 0xa91d91eb91c61e63}, // TypeId of MessageRow's props
     }},
    {"2.0.102170",
     .fn = {
        [CP_DISPATCH] = {0x10aa02080, 0x40, 0xc1b8bafd3d06b859},
        [CP_DROP]     = {0x10a961680, 0x40, 0x925f7891ef0e5f5f},
        [CP_ROW]      = {0x10674fd74, 0x40, 0x49eb5c77f1f51ac8},
        [CP_TOOLBAR]  = {0x10661f244, 0x40, 0x38db78f5182c94c2},
        [CP_REPLY]    = {0x103a3bd04, 0x40, 0x270e3aa4e8bee66f},
        [CP_EDIT]     = {0x103a3bbd8, 0x40, 0xe938c786602ad4f1},
        [CP_ERR_DROP] = {0x10adbe438, 0x40, 0xac851836f1d36df8},
        [QR_LISTEN]   = {0x103b83768, 0x40, 0xbd6cf995600d204e},
        [QR_CANCEL]   = {0x103d11c54, 0x40, 0x7c9ddbd7b40fae4c},
        [QR_PLACE]    = {0x10aa15104, 0x40, 0x2ef5cad70d7f8d2e},
        [QR_VIEW]     = {0x10aa0160c, 0x18, 0x2cf2b9f06475a2b9},
        [QR_ALONE]    = {0x10a92ed2c, 0x1c0, 0xbbed553e2116b776},
        [QR_ALONE_IN] = {0x10a984b18, 0x1e8, 0x42e9e08eb8cd6053},
     },
     .start = {
        [CP_DISPATCH] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [CP_ROW]      = START(A64(0x6db82beb), A64(0x6d0123e9), A64(0xa9026ffc), A64(0xa90367fa)),   // stp d11, d10, [sp, #-0x80]!; stp d9, d8; stp x28, x27 / x26, x25
        [CP_TOOLBAR]  = START(A64(0xd10483ff), A64(0xa90d6ffc), A64(0xa90e5ff8), A64(0xa90f57f6)),   // sub sp, sp, #0x120; stp x28, x27 / x24, x23 / x22, x21
        [QR_PLACE]    = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
     },
     .data = {
        [CP_PANE_TYPE] = {0x110cb4da0, 0x10, 0xbbc09f99db8c3f2a}, // TypeId of ChatPaneView
        [CP_ROW_TYPE]  = {0x1134def50, 0x10, 0xa91d91eb91c61e63}, // TypeId of MessageRow's props
     }},
#endif
    {0},
};
