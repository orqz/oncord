// SPDX-License-Identifier: GPL-3.0-or-later
// AccountPanelServerProfile: your avatar and name in the user panel, and Phoenix's own way to open a profile.
#include "../../preload/native/overlay.h"
#include "../../preload/native/view.h"

// AP_TRIGGER  (node, ...) -> node: makes the avatar and name in the account row clickable. Its one caller is
//             PANEL_ACCOUNT (call_timer), right after "account-target". On Linux it's what that function ends
//             with, and has no other caller.
// AP_GUILD    (&Workspace, &App) -> Option<server id>: the open one. The function before JumpToTop's JT_CHANNEL;
//             both read the same RouteModel.
// AP_OPEN     (&mut Workspace, person, Option<channel>, f32 x, f32 y, window, cx): the small profile at a point,
//             in the server that AP_GUILD names. It fills a request of 0x120 bytes, the person at +0x118, and
//             gives it to the builder that formats "profile-{user}".
// The rest: chat_pane.h, overlay.h (OVERLAYS), view.h and JumpToTop (UPGRADE, DROP, UPDATE, TYPE, NAME), boxes.h
// and mouse.h (as SpotifyControls)
enum {
    AP_OVERLAYS = CP_NFN,
    AP_UPGRADE,
    AP_DROP,
    AP_UPDATE,
    AP_TEXT_NEW,
    AP_TEXT_INTO_ANY,
    AP_STYLE_DEBUG,
    AP_NODE_STYLE,
    AP_NODE_DATA,
    AP_NODE_RARE,
    AP_IS_OVER,
    AP_TRIGGER,
    AP_GUILD,
    AP_OPEN,
    AP_NFN
};
enum { AP_TYPE = CP_NDATA, AP_NAME, AP_NDATA };
#define AP_NAME_LEN 0x2f

static const struct native_build AP_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [CP_DISPATCH] = {0x166d5ee0, 0x40, 0x66af24e7f5dda34f},
        [CP_DROP] = {0x165294d0, 0x40, 0xef959b72e1abce6e},
        [CP_ROW] = {0x11331662, 0x40, 0xefd0a59cf2ca2f96},
        [CP_TOOLBAR] = {0x111ab48f, 0x40, 0x40bf455e6c6e4396},
        [CP_REPLY] = {0xe5ee5a5, 0x40, 0xc7e034e47f2fbeb2},
        [CP_EDIT] = {0xe5ee465, 0x40, 0xfa366218bcc8c38f},
        [CP_ERR_DROP] = {0x169e803d, 0x40, 0x2b00c2f7163d2d5c},
        [AP_OVERLAYS] = {0x11d602de, 0x40, 0x418829492f88fd55},
        [AP_UPGRADE] = {0x166b77d0, 0x40, 0x0500c022c534faaf},
        [AP_DROP] = {0xe6abae0, 0x40, 0x90c3cb56fcc16e44},
        [AP_UPDATE] = {0x16698000, 0x40, 0xafb5391bc6db0a93},
        [AP_TEXT_NEW] = {0x152490c0, 0x180, 0x55590f5f35e99e17},
        [AP_TEXT_INTO_ANY] = {0x1571af90, 0x40, 0x087550e31632ce8c},
        [AP_STYLE_DEBUG] = {0x167487b0, 0xab0, 0xa264eeeee4e02ccc},
        [AP_NODE_STYLE] = {0xb1079c2, 0x7a, 0x0cbba21df3cd5971},
        [AP_NODE_DATA] = {0x15068460, 0x40, 0x33afc03823e16081},
        [AP_NODE_RARE] = {0x14dab5d0, 0x40, 0xde1602eca8817402},
        [AP_IS_OVER] = {0x166b1a90, 0x40, 0xd34c5ec2bf8393e8},
        [AP_TRIGGER] = {0x11edf19f, 0x39, 0x3632114b6c0d7b34},
        [AP_GUILD] = {0x11d4604a, 0x87, 0x57eb7d0b32961df6},
        [AP_OPEN] = {0x11d68a7c, 0xb0, 0xdf5b93a642c7985a},
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x08, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x8c8
        [CP_ROW] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x68, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xa68
        [CP_TOOLBAR] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xd8
        [AP_OVERLAYS] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x78, 0x09, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x978
        [AP_TRIGGER] = START(0x53, 0x48, 0x83, 0xec, 0x10, 0x48, 0x8d, 0x44, 0x24, 0x08, 0x48, 0x89, 0x38, 0x48, 0x89, 0xc7),   // push rbx; sub rsp, 0x10; lea rax, [rsp + 8]; mov qword ptr [rax], rdi; mov rdi, rax
     },
     .data = {
        [CP_PANE_TYPE] = {0x174df70, 0x10, 0xbbc09f99db8c3f2a},
        [CP_ROW_TYPE] = {0x177b240, 0x10, 0xa91d91eb91c61e63},
        [AP_TYPE] = {0x176c370, 0x10, 0x2b38d0f8467c11e3},   // TypeId of Workspace
        [AP_NAME] = {0x1965f52, 0x2f, 0x8974215c17623430},
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [CP_DISPATCH] = {0xb95c030, 0x40, 0xea5340faebb9b7f5},
        [CP_DROP] = {0xb858cd0, 0x40, 0x45a482f6e6f5dbbd},
        [CP_ROW] = {0x7f7c7cd, 0x40, 0x7783a3a1c2974b49},
        [CP_TOOLBAR] = {0x7dd6d1f, 0x40, 0x7b11b0890f48a24a},
        [CP_REPLY] = {0x5e4dbd0, 0x40, 0x5624745a4ab100b0},
        [CP_EDIT] = {0x5e4da66, 0x40, 0x01cde38c6e28bcc3},
        [CP_ERR_DROP] = {0xdce5dd8, 0x40, 0x60ee588b63f9a9e1},
        [AP_OVERLAYS] = {0x89e80df, 0x40, 0x9bb0155d1f2a8a5c},
        [AP_UPGRADE] = {0xb92fe40, 0x40, 0xb20e81a79f759797},
        [AP_DROP] = {0x773b, 0x40, 0x6e9cfa65916683aa},
        [AP_UPDATE] = {0xb927da0, 0x40, 0x101f433678753118},
        [AP_TEXT_NEW] = {0xb0ee790, 0x159, 0xef9df3ffb8fcd472},
        [AP_TEXT_INTO_ANY] = {0xb4b53a0, 0x40, 0x9aae3d5c6560257d},
        [AP_STYLE_DEBUG] = {0xcfefa00, 0xb69, 0xe6d2a37fdbc22747},
        [AP_NODE_STYLE] = {0x7947d3f, 0x7d, 0x3ae37d0a47d64b44},
        [AP_NODE_DATA] = {0xafbaa30, 0x40, 0x6a435449877aef0d},
        [AP_NODE_RARE] = {0xae2d9a0, 0x40, 0x7d005ac9156639bb},
        [AP_IS_OVER] = {0xb92d100, 0x40, 0x87ed6db97624f657},
        [AP_TRIGGER] = {0x11cf3524, 0x229, 0x9cacab84bd4b95d9},
        [AP_GUILD] = {0x89bd09e, 0x94, 0x4ac145c3d5151bb7},
        [AP_OPEN] = {0x89f3841, 0xd9, 0x2199202e8ff9b953},
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x38, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xa38
        [CP_ROW] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x78, 0x0b, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xb78
        [CP_TOOLBAR] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x01, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x108
        [AP_OVERLAYS] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x48, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xa48
        [AP_TRIGGER] = START(0x55, 0x56, 0x48, 0x83, 0xec, 0x68, 0x48, 0x8d, 0x6c, 0x24, 0x60, 0x48, 0xc7, 0x45, 0x00, 0xfe, 0xff, 0xff, 0xff),   // push rbp; push rsi; sub rsp, 0x68; lea rbp, [rsp + 0x60]; mov qword ptr [rbp], 0xfffffffffffffffe
     },
     .data = {
        [CP_PANE_TYPE] = {0x14368b60, 0x10, 0xbbc09f99db8c3f2a},
        [CP_ROW_TYPE] = {0x17142a40, 0x10, 0xa91d91eb91c61e63},
        [AP_TYPE] = {0x141102a0, 0x10, 0x2b38d0f8467c11e3},   // TypeId of Workspace
        [AP_NAME] = {0x14113167, 0x2f, 0x8974215c17623430},
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [CP_DISPATCH] = {0x10aa02080, 0x40, 0xc1b8bafd3d06b859},
        [CP_DROP] = {0x10a961680, 0x40, 0x925f7891ef0e5f5f},
        [CP_ROW] = {0x10674fd74, 0x40, 0x49eb5c77f1f51ac8},
        [CP_TOOLBAR] = {0x10661f244, 0x40, 0x38db78f5182c94c2},
        [CP_REPLY] = {0x103a3bd04, 0x40, 0x270e3aa4e8bee66f},
        [CP_EDIT] = {0x103a3bbd8, 0x40, 0xe938c786602ad4f1},
        [CP_ERR_DROP] = {0x10adbe438, 0x40, 0xee9c66cfd524de41},
        [AP_OVERLAYS] = {0x106faaa9c, 0x40, 0x5751312807ff122c},
        [AP_UPGRADE] = {0x10ab54cc8, 0x40, 0x39f66bb9ec318c7c},
        [AP_DROP] = {0x103aafec4, 0x40, 0x39a6555d8c6e57e9},
        [AP_UPDATE] = {0x10a9e7b14, 0x40, 0xf4bdfa98f210468a},
        [AP_TEXT_NEW] = {0x109fafbf8, 0x134, 0x544e16941d994b9b},
        [AP_TEXT_INTO_ANY] = {0x10a2536a4, 0x40, 0x3788fdf466798796},
        [AP_STYLE_DEBUG] = {0x10aa3e2fc, 0xa20, 0x775777af65181cea},
        [AP_NODE_STYLE] = {0x105e987a0, 0x9c, 0x8de5ce92f50e181c},
        [AP_NODE_DATA] = {0x109d01204, 0x40, 0x14510e49a4391367},
        [AP_NODE_RARE] = {0x109c4594c, 0x40, 0xd6c5853129e155e2},
        [AP_IS_OVER] = {0x10a9edc3c, 0x40, 0x209a5d65c397bf9a},
        [AP_TRIGGER] = {0x1072b96f4, 0x84, 0xe2d08174bf8fe719},
        [AP_GUILD] = {0x106f96aa4, 0xa4, 0xc609f23bacab4265},
        [AP_OPEN] = {0x106fb208c, 0xa8, 0x56b040d0dda4b014},
     },
     .start = {
        [CP_DISPATCH] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [CP_ROW] = START(A64(0x6db82beb), A64(0x6d0123e9), A64(0xa9026ffc), A64(0xa90367fa)),   // stp d11, d10, [sp, #-0x80]!; stp d9, d8; stp x28, x27 / x26, x25
        [CP_TOOLBAR] = START(A64(0xd10483ff), A64(0xa90d6ffc), A64(0xa90e5ff8), A64(0xa90f57f6)),   // sub sp, sp, #0x120; stp x28, x27 / x24, x23 / x22, x21
        [AP_OVERLAYS] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [AP_TRIGGER] = START(A64(0xd100c3ff), A64(0xa9014ff4), A64(0xa9027bfd), A64(0x910083fd)),   // sub sp, sp, #0x30; stp x20, x19, [sp, #0x10]; stp x29, x30, [sp, #0x20]; add x29, sp, #0x20
     },
     .data = {
        [CP_PANE_TYPE] = {0x110cb4190, 0x10, 0xbbc09f99db8c3f2a},
        [CP_ROW_TYPE] = {0x1134de350, 0x10, 0xa91d91eb91c61e63},
        [AP_TYPE] = {0x1109ef498, 0x10, 0x2b38d0f8467c11e3},   // TypeId of Workspace
        [AP_NAME] = {0x1109b4cd1, 0x2f, 0x8974215c17623430},
     }},
#endif
    {0},
};
