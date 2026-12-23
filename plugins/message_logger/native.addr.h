// SPDX-License-Identifier: GPL-3.0-or-later
// MessageLogger: where Phoenix makes a message's text and its colours.

// MLOG_PREP    prep(out, &Message, ...), the message preparation: calls the markup builder of
//              mention_avatars/native.addr.h (MA_PREP) with the message's id, at +0x1e8
// MLOG_PUSH    push(builder, text, len, &style): text into the builder's string (+0), a run {len,
//              style} into its list (+0x18, 0x68 bytes each). The first call in MA_RUN.
// MLOG_COLOR   color(out Hsla, theme, flags, &inherited, &style): the one function that reads the
//              style's flags 0x57, 0x54, 0x55, 0x53, 0x4a (link), the mention look 0x28, then the
//              custom colour 0x20/0x24
// MLOG_BACK    back(node, &{ptr, u32 tag, u32 back, u32 bar}) -> node: with tag 1 a row's
//              background and the bar at its left, 0xRRGGBBAA. In MessageRow's render (CP_ROW), the
//              call after the row's byte 0x25f is read.

// MLOG_KIND    kind(store, &Message, in a server) -> u8, why a message is hidden: 0 suspended, 1
//              blocked, 2 ignored, 3 spam, 4 unlinked player, 0xff shown. The one caller of the
//              function that tests the message's byte 0x212 with 2. The answer is kept at the chat
//              message's +0x6c9 (timeline.rs line 939 counts the group). Id +0x1e8, type +0x2ab.
// MLOG_LABEL   label(out, kind, count, authors, n): the one function with BLOCKED_MESSAGE_COUNT
// MLOG_GROUP   called with a group {first's place, first's id, count, u8 kind} right before its
//              label: authors(out, &group, messages, n). macOS: that one branches too early to
//              hook, so its caller.
// MLOG_FOLDED  folded(out, self, &{authors, n, first's id, count, u8 kind}, ...): the row
//              "collapsed-label" (discord-desktop-chat's gates.rs)
// The CP_ rows are chat_pane.h's.
#include "../../preload/native/chat_pane.h"

enum { MLOG_PREP = CP_NFN, MLOG_PUSH, MLOG_COLOR, MLOG_BACK, MLOG_KIND, MLOG_LABEL, MLOG_GROUP, MLOG_FOLDED, MLOG_NFN };
enum { MLOG_NDATA = CP_NDATA };

static const struct native_build MLOG_BUILDS[] = {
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
        [MLOG_PREP]  = {0x12769cc5, 0x40,  0xeb99183c00f962d0},   // (its start only)
        [MLOG_PUSH]  = {0x1404ea36, 0x40,  0xf231d14dcf1ab6ca},   // (its start only)
        [MLOG_COLOR] = {0x1271b814, 0x175, 0xd13ba5d8d9c5cf1d},   // the whole function
        [MLOG_BACK]  = {0x11219775, 0x1a9, 0x2fdf7e4bb19f5ba1},   // the whole function
        [MLOG_KIND]  = {0x18268289, 0x7e, 0x70156e61e56a3224},   // the whole function
        [MLOG_LABEL] = {0x1826a4ba, 0x5ca, 0xfbb3c56cec7c3d4b},   // the whole function
        [MLOG_GROUP] = {0x1632a2b0, 0xc0, 0x509c6a96972f9bac},   // the whole function
        [MLOG_FOLDED] = {0xe99684c, 0x1759, 0x371f0f7c5435717c},   // the whole function
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x08, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x8c8
        [CP_ROW]      = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x68, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xa68
        [CP_TOOLBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xd8
        [MLOG_PREP]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x1000
        [MLOG_PUSH]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x48),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x48
        [MLOG_COLOR] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x30, 0x49, 0x89, 0xf6),   // push r15, r14, r13, r12, rbx; sub rsp, 0x30; mov r14, rsi
        [MLOG_BACK]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x28, 0x49, 0x89, 0xfe, 0x83, 0x7e, 0x08, 0x01),   // push rbp, r15, r14, rbx; sub rsp, 0x28; mov r14, rdi; cmp dword ptr [rsi + 8], 1
        [MLOG_KIND]  = START(0x55, 0x41, 0x56, 0x53, 0x89, 0xd5, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp, r14, rbx; mov ebp, edx; mov rbx, rsi; mov r14, rdi (then a call: hook_call)
        [MLOG_LABEL] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x58),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x58
        [MLOG_GROUP] = START(0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x30, 0x48, 0x89, 0xfb, 0x80, 0x7e, 0x18, 0x04),   // push r15, r14, rbx; sub rsp, 0x30; mov rbx, rdi; cmp byte ptr [rsi + 0x18], 4
        [MLOG_FOLDED] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x1000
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
        [MLOG_PREP]  = {0xdb70c26, 0x40,  0x29fae8651393bd7d},   // (its start only)
        [MLOG_PUSH]  = {0xa0dca2e, 0x40,  0x66e60c37aa0d991a},   // (its start only)
        [MLOG_COLOR] = {0xfb72467, 0x15e, 0xadbb32840340d39a},   // the whole function
        [MLOG_BACK]  = {0x7e77ff1, 0x172, 0x311f9342fe4ee7f4},   // the whole function
        [MLOG_KIND]  = {0x1165567d, 0x7c, 0xeb1d30aaef7f4cce},   // the whole function
        [MLOG_LABEL] = {0x11657dc3, 0x543, 0xbaa7ccda6aa5fd2f},   // the whole function
        [MLOG_GROUP] = {0xf7f6280, 0x3a, 0x4cd243524962d92b},   // the whole function
        [MLOG_FOLDED] = {0x60ce8a0, 0x165f, 0x54a3b07ea22be595},   // the whole function
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x38, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xa38
        [CP_ROW]      = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x78, 0x0b, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xb78
        [CP_TOOLBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x01, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x108
        [MLOG_PREP]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0x68, 0x1d, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; mov eax, 0x1d68
        [MLOG_PUSH]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x68),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x68
        [MLOG_COLOR] = START(0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x50, 0x48, 0x89, 0xd7),   // push r15, r14, rsi, rdi, rbx; sub rsp, 0x50; mov rdi, rdx
        [MLOG_BACK]  = START(0x55, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x68, 0x48, 0x8d, 0x6c, 0x24, 0x60, 0x0f, 0x29, 0x75, 0xf0),   // push rbp, rsi, rdi, rbx; sub rsp, 0x68; lea rbp, [rsp + 0x60]; movaps [rbp - 0x10], xmm6
        [MLOG_KIND]  = START(0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x20, 0x44, 0x89, 0xc3, 0x48, 0x89, 0xd6, 0x48, 0x89, 0xcf),   // push rsi, rdi, rbx; sub rsp, 0x20; mov ebx, r8d; mov rsi, rdx; mov rdi, rcx
        [MLOG_LABEL] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x88, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x88
        [MLOG_GROUP] = START(0x53, 0x48, 0x8b, 0x02, 0x4c, 0x8b, 0x52, 0x10, 0x4d, 0x89, 0xd3, 0x49, 0x01, 0xc3),   // push rbx; mov rax, [rdx]; mov r10, [rdx + 0x10]; mov r11, r10; add r11, rax
        [MLOG_FOLDED] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0x98, 0x1c, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; mov eax, 0x1c98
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
        [MLOG_PREP]  = {0x107b19a20, 0x40,  0x6bc44a09bcf70628},   // (its start only)
        [MLOG_PUSH]  = {0x109227824, 0x40,  0xd6fcef9f244d702e},   // (its start only)
        [MLOG_COLOR] = {0x107ac9de8, 0x17c, 0x85ef7dbef0b58c78},   // the whole function
        [MLOG_BACK]  = {0x10669ff24, 0x1b4, 0x9628f3bf5a572db8},   // the whole function
        [MLOG_KIND]  = {0x10c671c8c, 0xac, 0x73f4ef42246ded79},   // the whole function
        [MLOG_LABEL] = {0x10c673a5c, 0x49c, 0x5e5777ff7bd15066},   // the whole function
        [MLOG_GROUP] = {0x10399697c, 0x670, 0xbe6a341469c0d201},   // the whole function
        [MLOG_FOLDED] = {0x103c27414, 0x14bc, 0x2f8cc4b6a55c20f9},   // the whole function
     },
     .start = {
        [CP_DISPATCH] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [CP_ROW]      = START(A64(0x6db82beb), A64(0x6d0123e9), A64(0xa9026ffc), A64(0xa90367fa)),   // stp d11, d10, [sp, #-0x80]!; stp d9, d8; stp x28, x27 / x26, x25
        [CP_TOOLBAR]  = START(A64(0xd10483ff), A64(0xa90d6ffc), A64(0xa90e5ff8), A64(0xa90f57f6)),   // sub sp, sp, #0x120; stp x28, x27 / x24, x23 / x22, x21
        [MLOG_PREP]  = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [MLOG_PUSH]  = START(A64(0xd10203ff), A64(0xa9045ff8), A64(0xa90557f6), A64(0xa9064ff4)),   // sub sp, #0x80; stp x24, x23 / x22, x21 / x20, x19
        [MLOG_COLOR] = START(A64(0xd10183ff), A64(0xa90357f6), A64(0xa9044ff4), A64(0xa9057bfd)),   // sub sp, #0x60; stp x22, x21 / x20, x19 / x29, x30
        [MLOG_BACK]  = START(A64(0xd10183ff), A64(0x6d0223e9), A64(0xa90357f6), A64(0xa9044ff4)),   // sub sp, #0x60; stp d9, d8 / x22, x21 / x20, x19
        [MLOG_KIND]  = START(A64(0xa9bd57f6), A64(0xa9014ff4), A64(0xa9027bfd), A64(0x910083fd)),   // stp x22, x21, [sp, #-0x30]!; stp x20, x19 / x29, x30; add x29, sp, #0x20
        [MLOG_LABEL] = START(A64(0xd10283ff), A64(0xa90567fa), A64(0xa9065ff8), A64(0xa90757f6)),   // sub sp, #0xa0; stp x26, x25 / x24, x23 / x22, x21
        [MLOG_GROUP] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
        [MLOG_FOLDED] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
     },
     .data = {
        [CP_PANE_TYPE] = {0x110cb4190, 0x10, 0xbbc09f99db8c3f2a}, // TypeId of ChatPaneView
        [CP_ROW_TYPE]  = {0x1134de350, 0x10, 0xa91d91eb91c61e63}, // TypeId of MessageRow's props
     }},
#endif
    {0},
};
