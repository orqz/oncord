// SPDX-License-Identifier: GPL-3.0-or-later
// MessageClickActions: Phoenix's message pane functions (chat_pane.h says what each one is;
// quick_reply and quick_mention have the same rows). How to find them:

// CP_REPLY, CP_EDIT  the command runner (Linux 0xe72ed8b, Windows 0x5f29f58, macOS 0x103af9fdc)
//                    switches on the command, 0 Reply, 1 Edit (from Sunbird's notes). It's the one
//                    caller of the one function in chat/message_command.rs; its panic Locations are
//                    chat.rs 1767:40, 1782:27, 1801:36 and 1808:37. Its callers include the pane's
//                    update callbacks, which pass the command. Each callback is the call_mut of one
//                    closure vtable, loaded by one function: the handler. The message menu calls
//                    that as handler(&data, app, &data[0x40], window), then CP_ERR_DROP on a
//                    non-zero result.

// CP_DISPATCH, CP_DROP  gpui's Window::dispatch_event. Linux: the call after the synthetic
//                       keystroke (tag 7 at [rsp+0x50], next to the "ArenaClearNeeded::clear called
//                       with a different App" panic); Windows, macOS: the one loader of
//                       "shiftcontrolalt...". Its early exit for an ignored event calls CP_DROP and
//                       returns (1, 0). MouseDown/MouseUp: position +8, click_count +0x10, button
//                       +0x18, modifiers +0x19 (macOS copies from +8, +0x10, +0x16 and +0x19).

// CP_TOOLBAR  the one caller of the quick reactions' builder (the only loader of
//             "bar-quick-name-"); reads props +0x58, then +0x64/+0x65/+0x66 before the React / Edit
//             / Reply buttons
// CP_ROW      CP_TOOLBAR's caller's caller; first checks row+0x228's type against CP_ROW_TYPE
// The two TypeIds have the same bytes on every OS.

// The rest: boxes.h and mouse.h, as AccountPanelServerProfile has them.

#include "../../preload/native/chat_pane.h"

enum {
    MCA_TEXT_NEW = CP_NFN,
    MCA_TEXT_INTO_ANY,
    MCA_STYLE_DEBUG,
    MCA_NODE_STYLE,
    MCA_NODE_DATA,
    MCA_NODE_RARE,
    MCA_IS_OVER,
    MCA_NFN
};

static const struct native_build MCA_BUILDS[] = {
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
        [MCA_TEXT_NEW] = {0x152490c0, 0x180, 0x55590f5f35e99e17},
        [MCA_TEXT_INTO_ANY] = {0x1571af90, 0x40, 0x087550e31632ce8c},
        [MCA_STYLE_DEBUG] = {0x167487b0, 0xab0, 0xa264eeeee4e02ccc},
        [MCA_NODE_STYLE] = {0xb1079c2, 0x7a, 0x0cbba21df3cd5971},
        [MCA_NODE_DATA] = {0x15068460, 0x40, 0x33afc03823e16081},
        [MCA_NODE_RARE] = {0x14dab5d0, 0x40, 0xde1602eca8817402},
        [MCA_IS_OVER] = {0x166b1a90, 0x40, 0xd34c5ec2bf8393e8},
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x08, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x8c8
        [CP_ROW]      = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x68, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xa68
        [CP_TOOLBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xd8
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
        [MCA_TEXT_NEW] = {0x15249400, 0x180, 0xcb8e6179f3f22366},
        [MCA_TEXT_INTO_ANY] = {0x1571b2d0, 0x40, 0x1d5fb18c6034bbfe},
        [MCA_STYLE_DEBUG] = {0x16748af0, 0xab0, 0xd058a45804870bfa},
        [MCA_NODE_STYLE] = {0xb107d02, 0x7a, 0xfbdeebf5bc4e650e},
        [MCA_NODE_DATA] = {0x150687a0, 0x40, 0x33afc03823e16081},
        [MCA_NODE_RARE] = {0x14dab910, 0x40, 0x4e2a82aae7484be3},
        [MCA_IS_OVER] = {0x166b1dd0, 0x40, 0xd34c5ec2bf8393e8},
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x08, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x8c8
        [CP_ROW]      = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x68, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xa68
        [CP_TOOLBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xd8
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
        [MCA_TEXT_NEW] = {0x15252a50, 0x180, 0x959ed3a7258fce61},
        [MCA_TEXT_INTO_ANY] = {0x15724920, 0x40, 0xbda7488934f47106},
        [MCA_STYLE_DEBUG] = {0x16752130, 0xab0, 0xa5b7d1799c82c9d4},
        [MCA_NODE_STYLE] = {0xb109cc2, 0x7a, 0x57b2ca4ab89491df},
        [MCA_NODE_DATA] = {0x15071df0, 0x40, 0x33afc03823e16081},
        [MCA_NODE_RARE] = {0x14db4f60, 0x40, 0x6994e8f0d1f35922},
        [MCA_IS_OVER] = {0x166bb410, 0x40, 0xd34c5ec2bf8393e8},
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x08, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x8c8
        [CP_ROW]      = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x68, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xa68
        [CP_TOOLBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xd8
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
        [MCA_TEXT_NEW] = {0xb0ee790, 0x159, 0xef9df3ffb8fcd472},
        [MCA_TEXT_INTO_ANY] = {0xb4b53a0, 0x40, 0x9aae3d5c6560257d},
        [MCA_STYLE_DEBUG] = {0xcfefa00, 0xb69, 0xe6d2a37fdbc22747},
        [MCA_NODE_STYLE] = {0x7947d3f, 0x7d, 0x3ae37d0a47d64b44},
        [MCA_NODE_DATA] = {0xafbaa30, 0x40, 0x6a435449877aef0d},
        [MCA_NODE_RARE] = {0xae2d9a0, 0x40, 0x7d005ac9156639bb},
        [MCA_IS_OVER] = {0xb92d100, 0x40, 0x87ed6db97624f657},
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x38, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xa38
        [CP_ROW]      = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x78, 0x0b, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xb78
        [CP_TOOLBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x01, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x108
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
        [MCA_TEXT_NEW] = {0xb0ee790, 0x159, 0x617700eb9decff53},
        [MCA_TEXT_INTO_ANY] = {0xb4b53a0, 0x40, 0xb79bd9113c04f9b5},
        [MCA_STYLE_DEBUG] = {0xcff1770, 0xb69, 0xd468e4f7265dcfe5},
        [MCA_NODE_STYLE] = {0x7947d3f, 0x7d, 0xd9200f3f07180cbc},
        [MCA_NODE_DATA] = {0xafbaa30, 0x40, 0x6a435449877aef0d},
        [MCA_NODE_RARE] = {0xae2d9a0, 0x40, 0x7d005ac9156639bb},
        [MCA_IS_OVER] = {0xb92d100, 0x40, 0x87ed6db97624f657},
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x38, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xa38
        [CP_ROW]      = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x78, 0x0b, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xb78
        [CP_TOOLBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x01, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x108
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
        [MCA_TEXT_NEW] = {0x109fafbf8, 0x134, 0x544e16941d994b9b},
        [MCA_TEXT_INTO_ANY] = {0x10a2536a4, 0x40, 0x3788fdf466798796},
        [MCA_STYLE_DEBUG] = {0x10aa3e2fc, 0xa20, 0x775777af65181cea},
        [MCA_NODE_STYLE] = {0x105e987a0, 0x9c, 0x8de5ce92f50e181c},
        [MCA_NODE_DATA] = {0x109d01204, 0x40, 0x14510e49a4391367},
        [MCA_NODE_RARE] = {0x109c4594c, 0x40, 0xd6c5853129e155e2},
        [MCA_IS_OVER] = {0x10a9edc3c, 0x40, 0x209a5d65c397bf9a},
     },
     .start = {
        [CP_DISPATCH] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [CP_ROW]      = START(A64(0x6db82beb), A64(0x6d0123e9), A64(0xa9026ffc), A64(0xa90367fa)),   // stp d11, d10, [sp, #-0x80]!; stp d9, d8; stp x28, x27 / x26, x25
        [CP_TOOLBAR]  = START(A64(0xd10483ff), A64(0xa90d6ffc), A64(0xa90e5ff8), A64(0xa90f57f6)),   // sub sp, sp, #0x120; stp x28, x27 / x24, x23 / x22, x21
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
        [MCA_TEXT_NEW] = {0x109fafbf8, 0x134, 0xfe081d1243915a08},
        [MCA_TEXT_INTO_ANY] = {0x10a2536a4, 0x40, 0xb03a143ae556de33},
        [MCA_STYLE_DEBUG] = {0x10aa3e2fc, 0xa20, 0xf579aacef6e596c8},
        [MCA_NODE_STYLE] = {0x105e987a0, 0x9c, 0xbd1174aff46e6498},
        [MCA_NODE_DATA] = {0x109d01204, 0x40, 0x14510e49a4391367},
        [MCA_NODE_RARE] = {0x109c4594c, 0x40, 0xd6c5853129e155e2},
        [MCA_IS_OVER] = {0x10a9edc3c, 0x40, 0x209a5d65c397bf9a},
     },
     .start = {
        [CP_DISPATCH] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [CP_ROW]      = START(A64(0x6db82beb), A64(0x6d0123e9), A64(0xa9026ffc), A64(0xa90367fa)),   // stp d11, d10, [sp, #-0x80]!; stp d9, d8; stp x28, x27 / x26, x25
        [CP_TOOLBAR]  = START(A64(0xd10483ff), A64(0xa90d6ffc), A64(0xa90e5ff8), A64(0xa90f57f6)),   // sub sp, sp, #0x120; stp x28, x27 / x24, x23 / x22, x21
     },
     .data = {
        [CP_PANE_TYPE] = {0x110cb4da0, 0x10, 0xbbc09f99db8c3f2a}, // TypeId of ChatPaneView
        [CP_ROW_TYPE]  = {0x1134def50, 0x10, 0xa91d91eb91c61e63}, // TypeId of MessageRow's props
     }},
#endif
    {0},
};
