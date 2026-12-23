// SPDX-License-Identifier: GPL-3.0-or-later
// VoiceMessages: dialog.addr.h's rows, the ones of a menu's rows (VM_PROPS, VM_WITH_ID, VM_WITH_ICON, VM_GROW:
// context_menu_api/native.addr.h), and

// VM_PLUS     makes the menu of the chat bar's "+": (out, the chat pane, cx). It loads "channel-attach" and
//             "record-voice-message", the row of Phoenix's own recorder, which Discord switches on for some.
// VM_ROWS     what VM_PLUS hands the finished rows to: (&Vec<MenuItem>) -> their Rc. Every menu uses it, so the
//             hook adds ours only while VM_PLUS runs.
// VM_APP      (cx) -> the App's own data. Before that recorder's row VM_PLUS calls it, and then a function that
//             asks Discord's switch and
// VM_MAY      (that data + 0x20, channel id) -> bool: may you send voice messages there? True in a DM, else bit 46 of
//             the permissions.
// VM_CREATE   libopus, in plain C: opus_encoder_create. It compares the rate with 8000, 12000, 16000, 24000 and
//             48000 and the application with 0x800 to 0x805.
// VM_ENCODE   opus_encode_float: calls the function that names "opus_encoder.c", with 24 bits and -2.
// VM_DESTROY  opus_encoder_destroy, which only frees: called where VM_CREATE's caller got an error.
//             Phoenix has them in Discord itself for recording voice messages; calls use another copy.

enum {
    VM_PLUS = DL_WAIT + 1,
    VM_ROWS,
    VM_PROPS,
    VM_WITH_ID,
    VM_WITH_ICON,
    VM_GROW,
    VM_APP,
    VM_MAY,
    VM_CREATE,
    VM_ENCODE,
    VM_DESTROY,
    VM_NFN
};

static const struct native_build VM_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [CP_DISPATCH] = {0x166d5ee0, 0x40, 0x66af24e7f5dda34f},
        [CP_DROP] = {0x165294d0, 0x40, 0xef959b72e1abce6e},
        [CP_ROW] = {0x11331662, 0x40, 0xefd0a59cf2ca2f96},
        [CP_TOOLBAR] = {0x111ab48f, 0x40, 0x40bf455e6c6e4396},
        [CP_REPLY] = {0xe5ee5a5,  0x40, 0xc7e034e47f2fbeb2},
        [CP_EDIT] = {0xe5ee465,  0x40, 0xfa366218bcc8c38f},
        [CP_ERR_DROP] = {0x169e803d, 0x40, 0x2b00c2f7163d2d5c},
        [DL_OVERLAYS] = {0x11d602de, 0x40,  0x418829492f88fd55},
        [DL_TO_ANY] = {0x12023c99, 0x40, 0xe6bc66c9fd753144},
        [DL_CALL] = {0x14c4c8c0, 0x40, 0x88e658a6c35528f5},
        [DL_NOTIFY] = {0x166a2580, 0x40,  0xcdcc3d5dd8ee6ac9},
        [DL_STYLE] = {0xb1079c2,  0x7a,  0x0cbba21df3cd5971},
        [DL_DEALLOC] = {0xfde41a5,  0x2d,  0x2f57e32cd23f58e5},
        [DL_WAIT] = {0x189ef94a, 0x40,  0x7f5fe6232d446847},
        [VM_PLUS] = {0xea49c3a, 0x40, 0x15a6e92ee9b90385},
        [VM_ROWS] = {0x11da605a, 0x40, 0xb74ee732e3755434},
        [VM_PROPS] = {0x1403dba6, 0x40, 0xa56e3d62f3087d4c},
        [VM_WITH_ID] = {0x11ac6b76, 0x40, 0x2cced85db0a2aab0},
        [VM_WITH_ICON] = {0x11d9f621, 0x40, 0xd99bb5672905e436},
        [VM_GROW] = {0x11da5fa0, 0x40, 0x931a92c5f0dc6fb6},
        [VM_APP] = {0xeaf7802, 0x40, 0xac15312830c7571b},
        [VM_MAY] = {0x17ba76a0, 0x40, 0x25a2323b0ce169eb},
        [VM_CREATE] = {0x13aceaf0, 0x40, 0xc9eb6687c27d43d1},
        [VM_ENCODE] = {0x13ad41a0, 0x40, 0xdefedd1a8e80621f},
        [VM_DESTROY] = {0x13aacd00, 0x40, 0x6a77d3e7138fc0c0},
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x08, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x8c8
        [CP_ROW] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x68, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xa68
        [CP_TOOLBAR] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xd8
        [DL_OVERLAYS] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x78, 0x09, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x978
        [DL_CALL] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x18),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x18
        [DL_WAIT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp, r15, r14, rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
        [VM_PLUS] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x68, 0x05, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x568
        [VM_ROWS] = START(0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x28, 0xb8, 0x01, 0x00, 0x00, 0x00, 0x48, 0x89, 0x04, 0x24),   // push r14; push rbx; sub rsp, 0x28; mov eax, 1; mov [rsp], rax
     },
     .data = {
        [CP_PANE_TYPE] = {0x174df70, 0x10, 0xbbc09f99db8c3f2a},   // TypeId of ChatPaneView
        [CP_ROW_TYPE] = {0x177b240, 0x10, 0xa91d91eb91c61e63},   // TypeId of MessageRow's props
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
        [DL_OVERLAYS] = {0x89e80df, 0x40, 0x9bb0155d1f2a8a5c},
        [DL_TO_ANY] = {0x8e7f05f, 0x40, 0xa11df8e4f255b8a2},
        [DL_CALL] = {0xad63940, 0x40, 0x3bbaa3af0f8e000c},
        [DL_NOTIFY] = {0xb929330, 0x40, 0x8e002300204e6eb8},
        [DL_STYLE] = {0x7947d3f, 0x7d, 0x3ae37d0a47d64b44},
        [DL_DEALLOC] = {0x6990220, 0x40, 0x11f49a13cc7549c7},
        [DL_WAIT] = NOT_HERE,   // Linux only
        [VM_PLUS] = {0x6172c92, 0x40, 0xbc3755c9875a09df},
        [VM_ROWS] = {0x8d07ecc, 0x40, 0x16688f45aad2884c},
        [VM_PROPS] = {0xa0c6b23, 0x40, 0xcb070d5ef96b60a2},
        [VM_WITH_ID] = {0x8b5f315, 0x40, 0x135022859cb1a3dd},
        [VM_WITH_ICON] = {0x8d054f2, 0x40, 0x59706a9f3fbd602c},
        [VM_GROW] = {0x8a33990, 0x40, 0xb811647c8f8eb552},
        [VM_APP] = {0x6246efd, 0x40, 0x53e24bfa99e3543b},
        [VM_MAY] = {0xc70c740, 0x40, 0x052756977a4293c9},
        [VM_CREATE] = {0x13872190, 0x40, 0x0a837fb3580d8675},
        [VM_ENCODE] = {0x138725d0, 0x40, 0xdf134f409e2b046d},
        [VM_DESTROY] = {0x13739150, 0x40, 0x3c075b545450f5e4},
     },
     .start = {
        [CP_DISPATCH] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x38, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xa38
        [CP_ROW] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x78, 0x0b, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xb78
        [CP_TOOLBAR] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x01, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x108
        [DL_OVERLAYS] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x48, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xa48
        [DL_CALL] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x58, 0x4c, 0x89, 0xce),   // push r15; push r14; push r12; push rsi; push rdi; push rbx; sub rsp, 0x58; mov rsi, r9
        [VM_PLUS] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x05, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x5a8
        [VM_ROWS] = START(0x55, 0x48, 0x83, 0xec, 0x50, 0x48, 0x8d, 0x6c, 0x24, 0x50, 0x48, 0xc7, 0x45, 0xf8, 0xfe, 0xff, 0xff, 0xff),   // push rbp; sub rsp, 0x50; lea rbp, [rsp + 0x50]; mov qword ptr [rbp - 8], -2
     },
     .data = {
        [CP_PANE_TYPE] = {0x14368b60, 0x10, 0xbbc09f99db8c3f2a},
        [CP_ROW_TYPE] = {0x17142a40, 0x10, 0xa91d91eb91c61e63},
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
        [DL_OVERLAYS] = {0x106faaa9c, 0x40, 0x5751312807ff122c},
        [DL_TO_ANY] = {0x1074b6938, 0x40, 0x0323d63bf69797d2},
        [DL_CALL] = {0x109bb94ec, 0x40, 0x4efa6e82a51ba79f},
        [DL_NOTIFY] = {0x10a9e8e0c, 0x40, 0x52321b65838ca427},
        [DL_STYLE] = {0x105e987a0, 0x9c, 0x8de5ce92f50e181c},
        [DL_DEALLOC] = {0x1050630c8, 0x4c, 0xecded33f6dbd295c},
        [DL_WAIT] = NOT_HERE,   // Linux only
        [VM_PLUS] = {0x103c8efa0, 0x40, 0xcfa93f8c0647a171},
        [VM_ROWS] = {0x10720241c, 0x40, 0xa5c97c30ab039057},
        [VM_PROPS] = {0x10921bcb4, 0x40, 0xab557b54df9b3244},
        [VM_WITH_ID] = {0x107097a74, 0x40, 0x63f1aa9e832e0782},
        [VM_WITH_ICON] = {0x1071ff8b4, 0x40, 0x93de941a96164d92},
        [VM_GROW] = {0x107202248, 0x30, 0xae255ae524e0fdb1},
        [VM_APP] = {0x103d06ea0, 0x40, 0x2a7323e5175305a9},
        [VM_MAY] = {0x10bba1860, 0x40, 0x687b6e6fafdf742b},
        [VM_CREATE] = {0x108c5f520, 0x40, 0x90c579380955028c},
        [VM_ENCODE] = {0x108c644bc, 0x40, 0xc85b0a08288a5999},
        [VM_DESTROY] = {0x108c5f0f8, 0x40, 0x45fafb590cd574d6},
     },
     .start = {
        [CP_DISPATCH] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [CP_ROW] = START(A64(0x6db82beb), A64(0x6d0123e9), A64(0xa9026ffc), A64(0xa90367fa)),   // stp d11, d10, [sp, #-0x80]!; stp d9, d8; stp x28, x27 / x26, x25
        [CP_TOOLBAR] = START(A64(0xd10483ff), A64(0xa90d6ffc), A64(0xa90e5ff8), A64(0xa90f57f6)),   // sub sp, sp, #0x120; stp x28, x27 / x24, x23 / x22, x21
        [DL_OVERLAYS] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [DL_CALL] = START(A64(0xd10203ff), A64(0xa9045ff8), A64(0xa90557f6), A64(0xa9064ff4)),   // sub sp, sp, #0x80; stp x24, x23, [sp, #0x40]; stp x22, x21, [sp, #0x50]; stp x20, x19, [sp, #0x60]
        [VM_PLUS] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25, [sp, #0x10]; stp x24, x23, [sp, #0x20]; stp x22, x21, [sp, #0x30]
        [VM_ROWS] = START(A64(0xd10143ff), A64(0xa9034ff4), A64(0xa9047bfd), A64(0x910103fd)),   // sub sp, sp, #0x50; stp x20, x19, [sp, #0x30]; stp x29, x30, [sp, #0x40]; add x29, sp, #0x40
     },
     .data = {
        [CP_PANE_TYPE] = {0x110cb4190, 0x10, 0xbbc09f99db8c3f2a},
        [CP_ROW_TYPE] = {0x1134de350, 0x10, 0xa91d91eb91c61e63},
     }},
#endif
    {0},
};
