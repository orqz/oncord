// SPDX-License-Identifier: GPL-3.0-or-later
// BetterUploadButton: chat_pane.h's rows, then the "+" button's pieces, found from its menu (the
// one that loads upload-file / CHAT_ATTACH_UPLOAD_A_FILE).

// BUB_BUILD_A/B  the "+" popover's two content builders, (out, &closure, window, cx). A borrows its
//                closure, B owns and drops it. On None or a released pane they write an empty
//                element (BUB_EMPTY of BUB_ELEM, then BUB_INTO out), as we do. The closure: the
//                pane's WeakEntity (0x20), a clone of pane + 0x2550 (0x20), a zero-sized closure at
//                +0x40.
// BUB_ELEM       data: the empty element's Location {path, its length, line, column}. The path is a
//                pointer, so the row is the 0x10 bytes after it.
// BUB_OPEN       the menu's "Upload a File" click: (&weak, &&App, &zero-sized, window) -> error
//                (for CP_ERR_DROP) or NULL
// BUB_FREE_B     drops B's closure (B does it itself on its way out)

// BUB_OPEN is the 42nd of the pane's handlers counting from Reply on Windows and macOS. On arm64
// the builders, BUB_EMPTY and BUB_INTO return through x8.
#include "../../preload/native/chat_pane.h"

enum { BUB_BUILD_A = CP_NFN, BUB_BUILD_B, BUB_OPEN, BUB_EMPTY, BUB_INTO, BUB_FREE_B, BUB_NFN };
enum { BUB_ELEM = CP_NDATA, BUB_NDATA };

static const struct native_build BUB_BUILDS[] = {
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
        [BUB_BUILD_A] = {0xe8a7383,  0x93,  0x31e7af4655593ddb},
        [BUB_BUILD_B] = {0xe8f1bb8,  0xb5,  0xd56ab309237dcb21},
        [BUB_OPEN]    = {0xe5f17a5,  0x140, 0x33782b3e7cc0e91a},
        [BUB_EMPTY]   = {0x1671b3a0, 0x40,  0x1b924889bd0f4e09},
        [BUB_INTO]    = {0x167605d0, 0x40,  0x32938860a7963e6a},
        [BUB_FREE_B]  = {0xe6746ac,  0x43,  0x57f67d617c0ecd92},
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x08, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x8c8
        [CP_ROW]      = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x68, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xa68
        [CP_TOOLBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xd8
        [BUB_BUILD_A] = START(0x41, 0x56, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x00, 0x00, 0x00, 0x48, 0x89, 0xfb, 0x4c, 0x8d, 0x74, 0x24, 0x20),   // push r14; push rbx; sub rsp, 0xa8; mov rbx, rdi; lea r14, [rsp + 0x20]
        [BUB_BUILD_B] = START(0x41, 0x56, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x00, 0x00, 0x00, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push r14; push rbx; sub rsp, 0xa8; mov rbx, rsi; mov r14, rdi
     },
     .data = {
        [CP_PANE_TYPE] = {0x174df70, 0x10, 0xbbc09f99db8c3f2a},   // TypeId of ChatPaneView
        [CP_ROW_TYPE]  = {0x177b240, 0x10, 0xa91d91eb91c61e63},   // TypeId of MessageRow's props
        [BUB_ELEM]     = {0x1ad68610, 0x10, 0x3bed68af9d50125c},   // the Location at 0x1ad68608, after its path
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
        [BUB_BUILD_A] = {0x6030f60, 0x8e,  0x02e086159f970ee2},
        [BUB_BUILD_B] = {0x6053280, 0xa1,  0xbb69b19d78bf7492},
        [BUB_OPEN]    = {0x5e515ca, 0x137, 0x3369ec973b38b5f0},
        [BUB_EMPTY]   = {0xcfd50a0, 0x40,  0x690bb66ef742e316},
        [BUB_INTO]    = {0xcffdc80, 0x40,  0x4f13378551ab73fa},
        [BUB_FREE_B]  = {0x86b0,    0x32,  0xdef287271cc2d046},
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x38, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xa38
        [CP_ROW]      = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x78, 0x0b, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xb78
        [CP_TOOLBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x01, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x108
        [BUB_BUILD_A] = START(0x56, 0x57, 0x48, 0x81, 0xec, 0xc8, 0x00, 0x00, 0x00, 0x4d, 0x89, 0xc8, 0x48, 0x89, 0xce),   // push rsi; push rdi; sub rsp, 0xc8; mov r8, r9; mov rsi, rcx
        [BUB_BUILD_B] = START(0x55, 0x56, 0x48, 0x81, 0xec, 0xd8, 0x00, 0x00, 0x00, 0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push rbp; push rsi; sub rsp, 0xd8; lea rbp, [rsp + 0x80]
     },
     .data = {
        [CP_PANE_TYPE] = {0x14368b60, 0x10, 0xbbc09f99db8c3f2a},  // TypeId of ChatPaneView
        [CP_ROW_TYPE]  = {0x17142a40, 0x10, 0xa91d91eb91c61e63},  // TypeId of MessageRow's props
        [BUB_ELEM]     = {0x1491b868, 0x10, 0x3bed68af9d50125c},   // the Location at 0x1491b860, after its path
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
        [BUB_BUILD_A] = {0x103bb4090, 0x94,  0x7d302a66ffedd5e2},   // out in x8
        [BUB_BUILD_B] = {0x103bd97bc, 0xc0,  0x7feebf7ca8cb361d},   // out in x8
        [BUB_OPEN]    = {0x103a3ed10, 0x12c, 0x22238b27b26f757c},
        [BUB_EMPTY]   = {0x10ab67214, 0x40,  0xefc6a6cf4e4aeab9},   // out in x8
        [BUB_INTO]    = {0x10ab837ac, 0x40,  0xe7b0858eb0444b33},   // out in x8
        [BUB_FREE_B]  = {0x103aa89fc, 0x40,  0x6d7fdae1921aa7ac},
     },
     .start = {
        [CP_DISPATCH] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [CP_ROW]      = START(A64(0x6db82beb), A64(0x6d0123e9), A64(0xa9026ffc), A64(0xa90367fa)),   // stp d11, d10, [sp, #-0x80]!; stp d9, d8; stp x28, x27 / x26, x25
        [CP_TOOLBAR]  = START(A64(0xd10483ff), A64(0xa90d6ffc), A64(0xa90e5ff8), A64(0xa90f57f6)),   // sub sp, sp, #0x120; stp x28, x27 / x24, x23 / x22, x21
        [BUB_BUILD_A] = START(A64(0xd10303ff), A64(0xa90a4ff4), A64(0xa90b7bfd), A64(0x9102c3fd)),   // sub sp, sp, #0xc0; stp x20, x19, [sp, #0xa0]; stp x29, x30, [sp, #0xb0]; add x29, sp, #0xb0
        [BUB_BUILD_B] = START(A64(0xd10343ff), A64(0xa90a57f6), A64(0xa90b4ff4), A64(0xa90c7bfd)),   // sub sp, sp, #0xd0; stp x22, x21, [sp, #0xa0]; stp x20, x19, [sp, #0xb0]; stp x29, x30, [sp, #0xc0]
     },
     .data = {
        [CP_PANE_TYPE] = {0x110cb4190, 0x10, 0xbbc09f99db8c3f2a}, // TypeId of ChatPaneView
        [CP_ROW_TYPE]  = {0x1134de350, 0x10, 0xa91d91eb91c61e63}, // TypeId of MessageRow's props
        [BUB_ELEM]     = {0x119f6f768, 0x10, 0x3bed68af9d50125c},   // the Location at 0x119f6f760, after its path
     }},
#endif
    {0},
};
