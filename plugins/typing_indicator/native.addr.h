// SPDX-License-Identifier: GPL-3.0-or-later
// TypingIndicator: where Phoenix draws a server channel's row in the channel list, same layouts on
// every OS. macOS: TI_LIST, TI_RENDER, TI_BUILD and TI_LABEL take out in x8.

// Text channels, news, forums and threads (discord_desktop_channel_list::mana_list):
// TI_ROW    (row, theme, ...), draws one row ("sidebar-channel", "channel-row"). It only reads the
//           row: + 0x78 the name and + 0x90 its screen reader text, both SharedStrings, + 0xd8 the
//           channel id, + 0xfc its type.
// TI_LIST   (out, captures, app, i), the list's "make row i" closure, which ends up in TI_ROW for
//           these
// TI_REVS   (view, app), lends the list its row numbers (rows as 16 bytes, key and number; the Vec
//           is first). view is the ChannelListRetained's entity id, two u32; the result is the view
//           + TI_VIEW_REVS. A row is kept while its number stays the same.
// TI_TOUCH  (view, indices, count), "make these rows again" (12 or 13 callers, all in the list's
//           updates)

// Voice and stage channels, a view each:
// TI_RENDER  ChannelRowView's render (channel_row_view.rs), (out, row, window, cx): the App at cx
//            +0, the row's entity id at +8
// TI_BUILD   the row's content (rows.rs, loads "ch-name"), (out, props, window, cx). props + 0x48
//            is the channel model: + 0x80/+ 0x88 its name as an Arc<str>, + 0x90 its id (props +
//            TI_PROPS_ID), + 0xb4 its type (u16, 2 voice, 13 stage).
// TI_LABEL   a text element from an Arc<str>, (out, builder, arc, len). The Arc is moved in: up to
//            23 bytes are copied inline and it's released, longer text keeps it. The channel name
//            is the call at TI_NAME_SITE in TI_BUILD (its return address: the call's end).

// TI_NOTIFY and TI_WAIT (Linux only) are redraw.h's, as in call_timer/native.addr.h.
enum { TI_RENDER, TI_BUILD, TI_LABEL, TI_LIST, TI_ROW, TI_REVS, TI_NFN, TI_NOTIFY = TI_NFN, TI_TOUCH, TI_WAIT };
enum { TI_NAME_SITE, TI_NDATA };
#define TI_PROPS_ID 0xd8
#define TI_VIEW_REVS 0x1c0
#define TI_ROW_NAME 0x78
#define TI_ROW_ID 0xd8
#define TI_ROW_SIZE 0x120
static const struct native_build TI_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [TI_RENDER] = {0xdbb954f,  0x40, 0x0a3d77471a20b0b2},
        [TI_BUILD]  = {0xdb85fa5,  0x40, 0xef20b8820db8f858},
        [TI_LABEL]  = {0xdab422a,  0x40, 0x4fa8e1b27eaefcb8},
        [TI_LIST]   = {0xdb2722a, 0x131f, 0x0dc974a588874ba6},   // whole
        [TI_ROW]    = {0xdb01328, 0x235b, 0xb35ba3e123fa569b},   // whole
        [TI_REVS]   = {0xdb2669c, 0xd4, 0xa4a302df28ceac7c},     // whole
        [TI_NOTIFY] = {0x166a2580, 0x40, 0xcdcc3d5dd8ee6ac9},
        [TI_TOUCH]  = {0xdb75b29, 0xd4, 0x6475baf4929cbaf3},     // whole
        [TI_WAIT]   = {0x189ef94a, 0x40, 0x7f5fe6232d446847},
     },
     .start = {
        [TI_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x58, 0x06, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x658
        [TI_BUILD]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x1000
        [TI_LABEL]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x81, 0xec, 0xf8, 0x02, 0x00, 0x00, 0x49, 0x89, 0xcf),   // push rbp, r15, r14, rbx; sub rsp, 0x2f8; mov r15, rcx
        [TI_LIST]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x18, 0x05, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x518
        [TI_ROW]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x08, 0x06, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x608
        [TI_REVS]   = START(0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x48, 0x48, 0x89, 0xf3, 0x48, 0x89, 0xfe, 0x4c, 0x8d, 0x74, 0x24, 0x20),   // push r14, rbx; sub rsp, 0x48; mov rbx, rsi; mov rsi, rdi; lea r14, [rsp+0x20]
        [TI_WAIT]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp, r15, r14, rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
     },
     .data = {
        [TI_NAME_SITE] = {0xdb893be, 0x6, 0xf9555a4f33728691},   // call [rip+x] -> TI_LABEL, the name's
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [TI_RENDER] = {0x3c91c51, 0x40, 0x8f98d043260db7cf},
        [TI_BUILD]  = {0x3d17ba8, 0x40, 0xa26169fe49dd4e84},
        [TI_LABEL]  = {0x3be9db6, 0x40, 0x4e6a1280c3b7010d},
        [TI_LIST]   = {0x3c48050, 0x5f, 0x1e77d6755c36d905},     // whole
        [TI_ROW]    = {0x3c207e7, 0x2573, 0x42ac149fbad75d1f},   // whole
        [TI_REVS]   = {0x3c47a90, 0xd8, 0x43e52812127bb03e},     // whole
        [TI_TOUCH]  = {0x3d11a42, 0xbb, 0x840248d303b46356},     // whole
        [TI_NOTIFY] = {0xb929330, 0x40, 0x8e002300204e6eb8},
     },
     .start = {
        [TI_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x06, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x6b8
        [TI_BUILD]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0x78, 0x16, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; mov eax, 0x1678
        [TI_LABEL]  = START(0x55, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x28, 0x03, 0x00, 0x00, 0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push rbp, rsi, rdi, rbx; sub rsp, 0x328; lea rbp, [rsp+0x80]
        [TI_LIST]   = START(0x56, 0x57, 0x48, 0x83, 0xec, 0x48, 0x48, 0x89, 0xce, 0x48, 0x8d, 0x4a, 0x38, 0x48, 0x8d, 0x42, 0x58),   // push rsi, rdi; sub rsp, 0x48; mov rsi, rcx; lea rcx, [rdx+0x38]; lea rax, [rdx+0x58]
        [TI_ROW]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x78, 0x06, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x678
        [TI_REVS]   = START(0x55, 0x56, 0x57, 0x48, 0x81, 0xec, 0x80, 0x00, 0x00, 0x00, 0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push rbp, rsi, rdi; sub rsp, 0x80; lea rbp, [rsp+0x80]
     },
     .data = {
        [TI_NAME_SITE] = {0x3d1b7e2, 0x5, 0x3e182ddb31f991fa},   // call TI_LABEL, the name's
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [TI_RENDER] = {0x102cd1bfc, 0x40, 0xaf2caa88ca77f0d3},
        [TI_BUILD]  = {0x102c21790, 0x40, 0xc900a94f5ed35832},
        [TI_LABEL]  = {0x102c5177c, 0x40, 0x57ec869013239654},
        [TI_LIST]   = {0x102c9a1e8, 0x44, 0xf2f8751272576d3b},     // whole
        [TI_ROW]    = {0x102c80cc4, 0x1b04, 0x20bbb53f7110837f},   // whole
        [TI_REVS]   = {0x102c99d1c, 0xec, 0x0c0f57edb93774b4},     // whole
        [TI_TOUCH]  = {0x102c1df30, 0xe0, 0x5c410ded059059d0},     // whole
        [TI_NOTIFY] = {0x10a9e8e0c, 0x40, 0x52321b65838ca427},
     },
     .start = {
        [TI_RENDER] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
        [TI_BUILD]  = START(A64(0x6db82beb), A64(0x6d0123e9), A64(0xa9026ffc), A64(0xa90367fa)),   // stp d11, d10, [sp, #-0x80]!; stp d9, d8; stp x28, x27; stp x26, x25
        [TI_LABEL]  = START(A64(0xa9bd57f6), A64(0xa9014ff4), A64(0xa9027bfd), A64(0x910083fd)),   // stp x22, x21, [sp, #-0x30]!; stp x20, x19; stp x29, x30; add x29, sp, #0x20
        [TI_LIST]   = START(A64(0xa9be4ff4), A64(0xa9017bfd), A64(0x910043fd), A64(0xaa0203e4)),   // stp x20, x19, [sp, #-0x20]!; stp x29, x30; add x29, sp, #0x10; mov x4, x2
        [TI_ROW]    = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27; stp x26, x25; stp x24, x23
        [TI_REVS]   = START(A64(0xd10183ff), A64(0xa9044ff4), A64(0xa9057bfd), A64(0x910143fd)),   // sub sp, sp, #0x60; stp x20, x19; stp x29, x30; add x29, sp, #0x50
     },
     .data = {
        [TI_NAME_SITE] = {0x102c2426c, 0x4, 0x1bbcd571bb9f8ea6},   // bl TI_LABEL, the name's
     }},
#endif
    {0},
};
