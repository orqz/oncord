// SPDX-License-Identifier: GPL-3.0-or-later
// QuickMention: chat_pane.h's rows (message_click_actions/native.addr.h says how each was found),
// composer.h's (gif_paste/native.addr.h), and what gets from the pane's handle to the pane:

// QM_UPGRADE      upgrade(out, &WeakEntity) -> Option<Entity> (32 bytes; its first u32 is 0 for
//                 None; macOS: out in x8)
// QM_ENTITY_DROP  drops the Entity
// QM_PANE_NAME    the type name the pane's own updates pass (0x2e bytes)
// All three as in the "+" button's pane update (Linux 0xe5f2552, Windows 0x5e52523, macOS
// 0x103a3f9e8).

#include "../../preload/native/chat_pane.h"

enum { QM_UPGRADE = CP_NFN, QM_ENTITY_DROP, QM_UPDATE, QM_INSERT, QM_NFN };
enum { QM_PANE_NAME = CP_NDATA, QM_EDITOR_NAME, QM_VTABLE, QM_EDITOR, QM_NDATA };

static const struct native_build QM_BUILDS[] = {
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
        [QM_UPGRADE]     = {0x166b77d0, 0x40, 0x0500c022c534faaf},
        [QM_ENTITY_DROP] = {0xe6abae0,  0x40, 0x90c3cb56fcc16e44},
        [QM_UPDATE]      = {0x16698000, 0x40, 0xafb5391bc6db0a93},
        [QM_INSERT]      = {0xe84597f,  0xcb, 0xd9df831bae34fd11},   // whole
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x08, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x8c8
        [CP_ROW]      = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x68, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xa68
        [CP_TOOLBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xd8
     },
     .data = {
        [CP_PANE_TYPE] = {0x174df70, 0x10, 0xbbc09f99db8c3f2a},   // TypeId of ChatPaneView
        [CP_ROW_TYPE]  = {0x177b240, 0x10, 0xa91d91eb91c61e63},   // TypeId of MessageRow's props
        [QM_PANE_NAME]   = {0x1a5fbf1, 0x2e, 0x18f3c9b05e448d8e},   // "discord_desktop_chat::chat::pane::ChatPaneView"
        [QM_EDITOR_NAME] = {0x1980d22, 0x36, 0x7567670630a6b87b},
        [QM_VTABLE]      = {0x1ad636e8, 0x18, 0xf1ce125072bc1815},   // {no drop, 0x18, 8}
        [QM_EDITOR]      = {0xea3f10a, 0x7, 0x1a373e12caf1bef9},   // lea rsi, [rdi + 0x1a90], in GifPaste's GP_SEND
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
        [QM_UPGRADE]     = {0x166b7b10, 0x40, 0x0500c022c534faaf},
        [QM_ENTITY_DROP] = {0xe6abe20,  0x40, 0xde7564da38a21622},
        [QM_UPDATE]      = {0x16698340, 0x40, 0xafb5391bc6db0a93},
        [QM_INSERT]      = {0xe845cbf,  0xcb, 0xb1f215dd76276ada},   // whole
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x08, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x8c8
        [CP_ROW]      = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x68, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xa68
        [CP_TOOLBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xd8
     },
     .data = {
        [CP_PANE_TYPE] = {0x174e070, 0x10, 0xbbc09f99db8c3f2a},   // TypeId of ChatPaneView
        [CP_ROW_TYPE]  = {0x177b340, 0x10, 0xa91d91eb91c61e63},   // TypeId of MessageRow's props
        [QM_PANE_NAME]   = {0x1a5fd11, 0x2e, 0x18f3c9b05e448d8e},   // "discord_desktop_chat::chat::pane::ChatPaneView"
        [QM_EDITOR_NAME] = {0x1980e42, 0x36, 0x7567670630a6b87b},
        [QM_VTABLE]      = {0x1ad63be8, 0x18, 0xf1ce125072bc1815},   // {no drop, 0x18, 8}
        [QM_EDITOR]      = {0xea3f44a, 0x7, 0x1a373e12caf1bef9},   // lea rsi, [rdi + 0x1a90], in GifPaste's GP_SEND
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
        [QM_UPGRADE]     = {0x166c1150, 0x40, 0x0500c022c534faaf},
        [QM_ENTITY_DROP] = {0xe6adde0,  0x40, 0x66bdc7ddfe893870},
        [QM_UPDATE]      = {0x166a1980, 0x40, 0xafb5391bc6db0a93},
        [QM_INSERT]      = {0xe847c7f,  0xcb, 0xd683854e7d2e131e},   // whole
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x08, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x8c8
        [CP_ROW]      = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x68, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xa68
        [CP_TOOLBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xd8
     },
     .data = {
        [CP_PANE_TYPE] = {0x174e870, 0x10, 0xbbc09f99db8c3f2a},   // TypeId of ChatPaneView
        [CP_ROW_TYPE]  = {0x177bb40, 0x10, 0xa91d91eb91c61e63},   // TypeId of MessageRow's props
        [QM_PANE_NAME]   = {0x1a605f1, 0x2e, 0x18f3c9b05e448d8e},   // "discord_desktop_chat::chat::pane::ChatPaneView"
        [QM_EDITOR_NAME] = {0x1981722, 0x36, 0x7567670630a6b87b},
        [QM_VTABLE]      = {0x1ad6c728, 0x18, 0xf1ce125072bc1815},   // {no drop, 0x18, 8}
        [QM_EDITOR]      = {0xea4140a, 0x7, 0x1a373e12caf1bef9},   // lea rsi, [rdi + 0x1a90], in GifPaste's GP_SEND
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
        [QM_UPGRADE]     = {0xb92fe40,  0x40, 0xb20e81a79f759797},
        [QM_ENTITY_DROP] = {0x773b,     0x40, 0x6e9cfa65916683aa},
        [QM_UPDATE]      = {0xb927da0,  0x40, 0x101f433678753118},
        [QM_INSERT]      = {0x5fc2ed0,  0xba, 0x802a62d3fd9b382d},   // whole
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x38, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xa38
        [CP_ROW]      = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x78, 0x0b, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xb78
        [CP_TOOLBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x01, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x108
     },
     .data = {
        [CP_PANE_TYPE] = {0x14368b60, 0x10, 0xbbc09f99db8c3f2a},  // TypeId of ChatPaneView
        [CP_ROW_TYPE]  = {0x17142a40, 0x10, 0xa91d91eb91c61e63},  // TypeId of MessageRow's props
        [QM_PANE_NAME]   = {0x148ff3a8, 0x2e, 0x18f3c9b05e448d8e},
        [QM_EDITOR_NAME] = {0x148ff55b, 0x36, 0x7567670630a6b87b},
        [QM_VTABLE]      = {0x14914df0, 0x18, 0xf1ce125072bc1815},   // {no drop, 0x18, 8}
        [QM_EDITOR]      = {0x615face, 0x7, 0x23b66ef999b75df7},   // lea rdx, [rcx + 0x1aa8], in GifPaste's GP_SEND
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
        [QM_UPGRADE]     = {0xb92fe40,  0x40, 0xb20e81a79f759797},
        [QM_ENTITY_DROP] = {0x773b,     0x40, 0x6e9cfa65916683aa},
        [QM_UPDATE]      = {0xb927da0,  0x40, 0x101f433678753118},
        [QM_INSERT]      = {0x5fc2ed0,  0xba, 0x94391be3d8658a8a},   // whole
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x38, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xa38
        [CP_ROW]      = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x78, 0x0b, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xb78
        [CP_TOOLBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x01, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x108
     },
     .data = {
        [CP_PANE_TYPE] = {0x1436db70, 0x10, 0xbbc09f99db8c3f2a},  // TypeId of ChatPaneView
        [CP_ROW_TYPE]  = {0x17147a50, 0x10, 0xa91d91eb91c61e63},  // TypeId of MessageRow's props
        [QM_PANE_NAME]   = {0x149043b8, 0x2e, 0x18f3c9b05e448d8e},
        [QM_EDITOR_NAME] = {0x1490456b, 0x36, 0x7567670630a6b87b},
        [QM_VTABLE]      = {0x14919e00, 0x18, 0xf1ce125072bc1815},   // {no drop, 0x18, 8}
        [QM_EDITOR]      = {0x615face, 0x7, 0x23b66ef999b75df7},   // lea rdx, [rcx + 0x1aa8], in GifPaste's GP_SEND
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
        [QM_UPGRADE]     = {0x10ab54cc8, 0x40,  0x39f66bb9ec318c7c},   // returns through x8
        [QM_ENTITY_DROP] = {0x103aafec4, 0x40,  0x39a6555d8c6e57e9},
        [QM_UPDATE]      = {0x10a9e7b14, 0x40,  0xf4bdfa98f210468a},
        [QM_INSERT]      = {0x103b71aac, 0x100, 0x46ddf2853fe49231},   // whole
     },
     .start = {
        [CP_DISPATCH] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [CP_ROW]      = START(A64(0x6db82beb), A64(0x6d0123e9), A64(0xa9026ffc), A64(0xa90367fa)),   // stp d11, d10, [sp, #-0x80]!; stp d9, d8; stp x28, x27 / x26, x25
        [CP_TOOLBAR]  = START(A64(0xd10483ff), A64(0xa90d6ffc), A64(0xa90e5ff8), A64(0xa90f57f6)),   // sub sp, sp, #0x120; stp x28, x27 / x24, x23 / x22, x21
     },
     .data = {
        [CP_PANE_TYPE] = {0x110cb4190, 0x10, 0xbbc09f99db8c3f2a}, // TypeId of ChatPaneView
        [CP_ROW_TYPE]  = {0x1134de350, 0x10, 0xa91d91eb91c61e63}, // TypeId of MessageRow's props
        [QM_PANE_NAME]   = {0x110cc250d, 0x2e, 0x18f3c9b05e448d8e},
        [QM_EDITOR_NAME] = {0x110cc2696, 0x36, 0x7567670630a6b87b},
        [QM_VTABLE]      = {0x119f6b090, 0x18, 0xf1ce125072bc1815},   // {no drop, 0x18, 8}
        [QM_EDITOR]      = {0x103c85270, 0x4, 0x99ba7ac0c8704f60},   // mov w8, #0x1a80, in GifPaste's GP_SEND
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
        [QM_UPGRADE]     = {0x10ab54cc8, 0x40,  0x39f66bb9ec318c7c},   // returns through x8
        [QM_ENTITY_DROP] = {0x103aafec4, 0x40,  0x7c4d87ca34e4adcb},
        [QM_UPDATE]      = {0x10a9e7b14, 0x40,  0xf4bdfa98f210468a},
        [QM_INSERT]      = {0x103b71aac, 0x100, 0xf37118b8dfc078e9},   // whole
     },
     .start = {
        [CP_DISPATCH] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [CP_ROW]      = START(A64(0x6db82beb), A64(0x6d0123e9), A64(0xa9026ffc), A64(0xa90367fa)),   // stp d11, d10, [sp, #-0x80]!; stp d9, d8; stp x28, x27 / x26, x25
        [CP_TOOLBAR]  = START(A64(0xd10483ff), A64(0xa90d6ffc), A64(0xa90e5ff8), A64(0xa90f57f6)),   // sub sp, sp, #0x120; stp x28, x27 / x24, x23 / x22, x21
     },
     .data = {
        [CP_PANE_TYPE] = {0x110cb4da0, 0x10, 0xbbc09f99db8c3f2a}, // TypeId of ChatPaneView
        [CP_ROW_TYPE]  = {0x1134def50, 0x10, 0xa91d91eb91c61e63}, // TypeId of MessageRow's props
        [QM_PANE_NAME]   = {0x110cc311d, 0x2e, 0x18f3c9b05e448d8e},
        [QM_EDITOR_NAME] = {0x110cc32a6, 0x36, 0x7567670630a6b87b},
        [QM_VTABLE]      = {0x119f6b090, 0x18, 0xf1ce125072bc1815},   // {no drop, 0x18, 8}
        [QM_EDITOR]      = {0x103c85270, 0x4, 0x99ba7ac0c8704f60},   // mov w8, #0x1a80, in GifPaste's GP_SEND
     }},
#endif
    {0},
};
