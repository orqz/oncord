// SPDX-License-Identifier: GPL-3.0-or-later
// PreviewMessage: the rows of chat_bar.h, then draft.h's. All of them are in the character counter of the chat
// bar, one of the two callers of CC_NEW (character_counter/native.addr.h), the one that takes the pane:

// PMSG_READ       read(&the App's entities, index, generation) -> Option<&dyn Any>, in two registers
// PMSG_TYPE       the TypeId it compares the answer with: RichTextState's
// PMSG_TEXT       its two loads of the text's pointer and length (+0x38, +0x40), or macOS' one
// PMSG_CHANNEL_AT its load of the pane's channel: Option<Id> at +0, a tag and the id
// PMSG_EDITOR     composer.h's
#include "../../preload/native/chat_bar.h"

enum { PMSG_READ = CB_NFN, PMSG_NFN, PMSG_WAIT = PMSG_NFN };
enum { PMSG_TYPE, PMSG_EDITOR, PMSG_PANE_TYPE, PMSG_TEXT, PMSG_CHANNEL_AT, PMSG_NDATA };

static const struct native_build PMSG_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [CB_PART]     = {0xc313d9f,  0x40, 0x5b8fb34db73d6f11},
        [CB_NEW]      = {0x12bf59a1, 0x40, 0x0960ed21ec378efb},
        [CB_INTO_ANY] = {0x15152ea0, 0x40, 0x1a6e2a67879e991b},
        [CB_TIP]      = {0x14bc4b00, 0x40, 0x9c379ff2f49afe3e},
        [CB_FOCUS]    = {0x166f4600, 0x40, 0xf1528e2f06c92ace},
        [CB_BOUNDS]   = {0x16710966, 0x11, 0xcf78b0b8b3963f8a},   // movups [r12 + 0x2c08], xmm0; mov [r12 + 0x2c18], r10
        [PMSG_READ]   = {0x16638d70, 0x40, 0x631ec2ac95866995},
        [PMSG_WAIT]   = {0x189ef94a, 0x40, 0x7f5fe6232d446847},
     },
     .start = {
        [CB_PART]     = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x38, 0x0c, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xc38
        [PMSG_WAIT]     = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp; push r15; push r14; push rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
     },
     .data = {
        [PMSG_TYPE]   = {0x175eb80, 0x10, 0x9f569b6385b0bd7b},   // TypeId of RichTextState
        [PMSG_EDITOR] = {0xea3f10a, 0x7, 0x1a373e12caf1bef9},
        [PMSG_PANE_TYPE] = {0x174df70, 0x10, 0xbbc09f99db8c3f2a},   // TypeId of ChatPaneView
        [PMSG_TEXT]   = {0xea534c0, 0x8, 0x19203d979afe5e45},   // mov r12, [r13 + 0x38]; mov r13, [r13 + 0x40]
        [PMSG_CHANNEL_AT] = {0xea53533, 0x7, 0x9bbb841f3bc36391},   // mov r12, [rax]; mov rbx, [rax + 8]
     }},
    {"2.0.102170",
     .fn = {
        [CB_PART]     = {0xc3140df,  0x40, 0x1e7896632313156c},
        [CB_NEW]      = {0x12bf5ce1, 0x40, 0x0960ed21ec378efb},
        [CB_INTO_ANY] = {0x151531e0, 0x40, 0x6e7e214795936ba1},
        [CB_TIP]      = {0x14bc4e40, 0x40, 0x0a316ed3965e8af6},
        [CB_FOCUS]    = {0x166f4940, 0x40, 0xf1528e2f06c92ace},
        [CB_BOUNDS]   = {0x16710ca6, 0x11, 0xcf78b0b8b3963f8a},   // movups [r12 + 0x2c08], xmm0; mov [r12 + 0x2c18], r10
        [PMSG_READ]   = {0x166390b0, 0x40, 0x631ec2ac95866995},
        [PMSG_WAIT]   = {0x189efe6a, 0x40, 0x8606e28c191b5e47},
     },
     .start = {
        [CB_PART]     = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x38, 0x0c, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xc38
        [PMSG_WAIT]     = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp; push r15; push r14; push rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
     },
     .data = {
        [PMSG_TYPE]   = {0x175ec80, 0x10, 0x9f569b6385b0bd7b},   // TypeId of RichTextState
        [PMSG_EDITOR] = {0xea3f44a, 0x7, 0x1a373e12caf1bef9},
        [PMSG_PANE_TYPE] = {0x174e070, 0x10, 0xbbc09f99db8c3f2a},   // TypeId of ChatPaneView
        [PMSG_TEXT]   = {0xea53800, 0x8, 0x19203d979afe5e45},   // mov r12, [r13 + 0x38]; mov r13, [r13 + 0x40]
        [PMSG_CHANNEL_AT] = {0xea53873, 0x7, 0x9bbb841f3bc36391},   // mov r12, [rax]; mov rbx, [rax + 8]
     }},
    {"2.0.102204",
     .fn = {
        [CB_PART]     = {0xc31609f,  0x40, 0xbe4c60b1dbab8bf1},
        [CB_NEW]      = {0x12bfc021, 0x40, 0x0960ed21ec378efb},
        [CB_INTO_ANY] = {0x1515c830, 0x40, 0xb04c4cade360f089},
        [CB_TIP]      = {0x14bce490, 0x40, 0x3ebeea8d2e2a7f07},
        [CB_FOCUS]    = {0x166fdf80, 0x40, 0xf1528e2f06c92ace},
        [CB_BOUNDS]   = {0x1671a2e6, 0x11, 0xcf78b0b8b3963f8a},   // movups [r12 + 0x2c08], xmm0; mov [r12 + 0x2c18], r10
        [PMSG_READ]   = {0x166426f0, 0x40, 0x631ec2ac95866995},
        [PMSG_WAIT]   = {0x189f94aa, 0x40, 0xad12dfb8e3576917},
     },
     .start = {
        [CB_PART]     = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x38, 0x0c, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xc38
        [PMSG_WAIT]     = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp; push r15; push r14; push rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
     },
     .data = {
        [PMSG_TYPE]   = {0x175f480, 0x10, 0x9f569b6385b0bd7b},   // TypeId of RichTextState
        [PMSG_EDITOR] = {0xea4140a, 0x7, 0x1a373e12caf1bef9},
        [PMSG_PANE_TYPE] = {0x174e870, 0x10, 0xbbc09f99db8c3f2a},   // TypeId of ChatPaneView
        [PMSG_TEXT]   = {0xea557c0, 0x8, 0x19203d979afe5e45},   // mov r12, [r13 + 0x38]; mov r13, [r13 + 0x40]
        [PMSG_CHANNEL_AT] = {0xea55833, 0x7, 0x9bbb841f3bc36391},   // mov r12, [rax]; mov rbx, [rax + 8]
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [CB_PART]     = {0x1889820, 0x40, 0xa88c32343bcacf0c},
        [CB_NEW]      = {0xe08253a, 0x40, 0xd6e689b3d4969a9f},
        [CB_INTO_ANY] = {0xb060660, 0x40, 0x1478f0b5d45ba9b4},
        [CB_TIP]      = {0xa5a29a0, 0x40, 0x0b0b9b3a92985010},
        [CB_FOCUS]    = {0xb974fb0, 0x40, 0xb59a3dcf3d7923a2},
        [CB_BOUNDS]   = {0xb9901b2, 0xf, 0x80f3ac0d22b99f94},   // movups [r13 + 0x2c08], xmm0; mov [r13 + 0x2c18], rsi
        [PMSG_READ]   = {0xb8ed1a0, 0x40, 0x19fa3910999e4f81},
     },
     .start = {
        [CB_PART]     = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x0c, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xcb8
     },
     .data = {
        [PMSG_TYPE]   = {0x1414ce00, 0x10, 0xad8c5411a9f176c3},
        [PMSG_EDITOR] = {0x615face, 0x7, 0x23b66ef999b75df7},
        [PMSG_PANE_TYPE] = {0x14368b60, 0x10, 0xbbc09f99db8c3f2a},
        [PMSG_TEXT]   = {0x617ec56, 0x8, 0xc72893843561f6ed},   // mov r13, [rdi + 0x38]; mov rdi, [rdi + 0x40]
        [PMSG_CHANNEL_AT] = {0x617eccd, 0x7, 0x5c8d2d61aceefe61},   // mov r13, [r15]; mov rbx, [r15 + 8]
     }},
    {"2.0.102170",
     .fn = {
        [CB_PART]     = {0x1889820, 0x40, 0xa88c32343bcacf0c},
        [CB_NEW]      = {0xe0a325a, 0x40, 0xd6e689b3d4969a9f},
        [CB_INTO_ANY] = {0xb060660, 0x40, 0xae87d15aa708cec3},
        [CB_TIP]      = {0xa5a29a0, 0x40, 0x3248f00c1b28a1b7},
        [CB_FOCUS]    = {0xb974fb0, 0x40, 0xb59a3dcf3d7923a2},
        [CB_BOUNDS]   = {0xb9901b2, 0xf, 0x80f3ac0d22b99f94},   // movups [r13 + 0x2c08], xmm0; mov [r13 + 0x2c18], rsi
        [PMSG_READ]   = {0xb8ed1a0, 0x40, 0x19fa3910999e4f81},
     },
     .start = {
        [CB_PART]     = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x0c, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xcb8
     },
     .data = {
        [PMSG_TYPE]   = {0x14151e10, 0x10, 0xad8c5411a9f176c3},
        [PMSG_EDITOR] = {0x615face, 0x7, 0x23b66ef999b75df7},
        [PMSG_PANE_TYPE] = {0x1436db70, 0x10, 0xbbc09f99db8c3f2a},
        [PMSG_TEXT]   = {0x617ec56, 0x8, 0xc72893843561f6ed},   // mov r13, [rdi + 0x38]; mov rdi, [rdi + 0x40]
        [PMSG_CHANNEL_AT] = {0x617eccd, 0x7, 0x5c8d2d61aceefe61},   // mov r13, [r15]; mov rbx, [r15 + 8]
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [CB_PART]     = {0x101260ca8, 0x40, 0xbf82d1c538628859},   // these four: out in x8
        [CB_NEW]      = {0x10811ddb4, 0x40, 0x12c44c177c913188},
        [CB_INTO_ANY] = {0x109d5f088, 0x40, 0x91b9e2c36ce6af69},
        [CB_TIP]      = {0x109730994, 0x40, 0x9b1048dea93d2f58},
        [CB_FOCUS]    = {0x10aa1305c, 0x40, 0x7d875ab426070033},
        [CB_BOUNDS]   = {0x10aa1d010, 0xc, 0x28715139d7364f73},   // mov w12, #0x2c08; str q0, [x20, x12]; str x15, [x20, #0x2c18]
        [PMSG_READ]   = {0x10ab1a24c, 0x40, 0x94dc3cc26121654b},
     },
     .start = {
        [CB_PART]     = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
     },
     .data = {
        [PMSG_TYPE]   = {0x1109ecfd0, 0x10, 0xad8c5411a9f176c3},
        [PMSG_EDITOR] = {0x103c85270, 0x4, 0x99ba7ac0c8704f60},
        [PMSG_PANE_TYPE] = {0x110cb4190, 0x10, 0xbbc09f99db8c3f2a},
        [PMSG_TEXT]   = {0x103c9638c, 0x4, 0x33390b3b21178b31},   // ldp x25, x24, [x24, #0x38]
        [PMSG_CHANNEL_AT] = {0x103c963d0, 0x4, 0x8d9f037945e21a9e},   // ldp x26, x25, [x21]
     }},
    {"2.0.102170",
     .fn = {
        [CB_PART]     = {0x101260ca8, 0x40, 0xbf82d1c538628859},   // these four: out in x8
        [CB_NEW]      = {0x10811ddd8, 0x40, 0x12c44c177c913188},
        [CB_INTO_ANY] = {0x109d5f088, 0x40, 0x106e019046fa9ba3},
        [CB_TIP]      = {0x109730994, 0x40, 0x9b1048dea93d2f58},
        [CB_FOCUS]    = {0x10aa1305c, 0x40, 0x7d875ab426070033},
        [CB_BOUNDS]   = {0x10aa1d010, 0xc, 0x28715139d7364f73},   // mov w12, #0x2c08; str q0, [x20, x12]; str x15, [x20, #0x2c18]
        [PMSG_READ]   = {0x10ab1a24c, 0x40, 0x94dc3cc26121654b},
     },
     .start = {
        [CB_PART]     = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
     },
     .data = {
        [PMSG_TYPE]   = {0x1109edbe0, 0x10, 0xad8c5411a9f176c3},
        [PMSG_EDITOR] = {0x103c85270, 0x4, 0x99ba7ac0c8704f60},
        [PMSG_PANE_TYPE] = {0x110cb4da0, 0x10, 0xbbc09f99db8c3f2a},
        [PMSG_TEXT]   = {0x103c9638c, 0x4, 0x33390b3b21178b31},   // ldp x25, x24, [x24, #0x38]
        [PMSG_CHANNEL_AT] = {0x103c963d0, 0x4, 0x8d9f037945e21a9e},   // ldp x26, x25, [x21]
     }},
#endif
    {0},
};
