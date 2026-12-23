// SPDX-License-Identifier: GPL-3.0-or-later
// RoleColorEverywhere: the markup walk and its text run push (mentions.h says what they do).

// RCE_WALK  the one function loading both UNKNOWN_GAME_PLACEHOLDER and CHANNEL_BROWSER_TITLE. For a
//           user mention it calls the resolver's slot 0x40 (the name) and, for plain text, 0x50
//           (the colour, stored at style +0x20) with (data, user). A role mention writes 0 at style
//           +0x28 and its colour at +0x3c.
// RCE_RUN   the callee it hands a link of kind 6 ({6, user id}, built on its stack just before); on
//           Linux called through a pointer

// The names outside chat. All of these were checked whole.
// RCE_HEADING  heading(id, id len, &name, count, server tag, server, .., .., icon, vtable, session,
//              app): a role's line in the member list; its id is the role's as text
// RCE_TEXT     text colour(node, 0xRRGGBBAA), the first call in the heading is for its text
// RCE_REACTOR  a person in the list of who reacted: (out, state, index). The state starts with the
//              server (tag, id); +0x10 the people (+0x18 their address, +0x20 how many; 0x28 bytes
//              each, the user at +0x10), +0x18 the client. It has the only "reactor-name".
// RCE_VOTER    a person in the list of a poll's votes. Linux: (out, state, index), the state as
//              above with the rows at +0x10 (16 bytes: tag 2 is a person, then their number) and the
//              people at +0x18, the client at +0x20. Windows and macOS have the person's part apart:
//              (person, server tag, server, client, app).
// RCE_NAME     name text(variant, colour tag, colour, Arc<str>, len, app), which both lists use for
//              the display name. Tag 10 takes a colour as 0xRRGGBBAA.
// RCE_ROLE     role(out, store, server tag, server, role) -> {Arc<str> or 0, len, colour}
// RCE_MEMBER   member colour(store, server, user) -> Option<u32>, what the resolver's slot 0x50 calls
// RCE_READ     read(out, client, location): locks the store, which is 0x10 after *out
// RCE_DROP     lets go of that lock
// RCE_SESSION  session(entity low, high, app) -> the session or 0; the client is 0x20 after it
// RCE_LINE     the typing line's text: (pieces, count, theme, ..) -> node. Its callers have the only
//              "typing-users-text". It gives each piece (0x20 bytes: a text, then 1 for bold) to
// RCE_PIECE    piece(out, text, style), the style being {u32 1 for bold, f32, u32 1 for a colour and
//              the colour as an Hsla, ..}, 0x6c bytes
// RCE_LINE2, RCE_PIECE2   Phoenix has both twice, for its two kinds of nodes. Windows has one piece
//              function for both.

enum {
    RCE_WALK,
    RCE_RUN,
    RCE_HEADING,
    RCE_TEXT,
    RCE_REACTOR,
    RCE_VOTER,
    RCE_NAME,
    RCE_ROLE,
    RCE_MEMBER,
    RCE_READ,
    RCE_DROP,
    RCE_SESSION,
    RCE_LINE,
    RCE_PIECE,
    RCE_LINE2,
    RCE_NFN,
    RCE_PIECE2 = RCE_NFN
};
enum { RCE_NDATA };

static const struct native_build RCE_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [RCE_WALK] = {0x12757604, 0x3d3f, 0xab7835112d540921},   // the whole function
        [RCE_RUN] = {0x1404d03a, 0xba, 0xe233c381d9a13996},      // the whole function
        [RCE_HEADING] = {0x11444d0b, 0xbdb, 0xadd5fd6c17f708aa},
        [RCE_TEXT] = {0x1148ebf2, 0x48, 0x7484e894a675b3e3},
        [RCE_REACTOR] = {0xd103ada, 0x9ca, 0xea15c042ae133ca2},
        [RCE_VOTER] = {0x1122a2f0, 0x8db, 0x0b11a1ac8995a930},
        [RCE_NAME] = {0x111c0845, 0x16a, 0x092c7bd45b79379c},
        [RCE_ROLE] = {0x1633afb0, 0x260, 0x828002ced3459cdf},
        [RCE_MEMBER] = {0x1a04cb30, 0x20, 0x7411c7b03c1bfbd5},
        [RCE_READ] = {0x17d22600, 0x110, 0x9e9d469218959dc5},
        [RCE_DROP] = {0xafa5501, 0x5a, 0x690d16a08dfc07f5},
        [RCE_SESSION] = {0x144548d0, 0x298, 0x1409136df3f8bd47},
        [RCE_LINE] = {0xe6e7f9d, 0x1d3, 0xf11f23b9b1c425ab},
        [RCE_PIECE] = {0x10e62651, 0x92, 0x7e0967d5ae9b69ff},
        [RCE_LINE2] = {0xe6e7dca, 0x1d3, 0xd26d3c1b550a3601},
        [RCE_PIECE2] = {0xe5f6b32, 0x92, 0x9912f0d06405355a},
     },
     .start = {
        [RCE_WALK] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x05, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x5a8
        [RCE_RUN] = START(0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x50, 0x4d, 0x89, 0xc6, 0x48, 0x89, 0xfb),   // push r15; push r14; push rbx; sub rsp, 0x50; mov r14, r8; mov rbx, rdi
        [RCE_HEADING] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x58, 0x01, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x158
        [RCE_TEXT] = START(0x53, 0x48, 0x83, 0xec, 0x20, 0x48, 0x89, 0xfb, 0x48, 0x89, 0x7c, 0x24, 0x08, 0x48, 0x8d, 0x7c, 0x24, 0x10),   // push rbx; sub rsp, 0x20; mov rbx, rdi; mov [rsp + 8], rdi; lea rdi, [rsp + 0x10]
        [RCE_REACTOR] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x68, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x268
        [RCE_VOTER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xe8, 0x01, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x1e8
        [RCE_NAME] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd0, 0x00, 0x00, 0x00),   // push rbp, r15, r14, r12, rbx; sub rsp, 0xd0
        [RCE_LINE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x18, 0x04, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x418
        [RCE_PIECE] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x00, 0x00, 0x00),   // push r15, r14, r12, rbx; sub rsp, 0xa8
        [RCE_LINE2] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x18, 0x04, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x418
        [RCE_PIECE2] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x00, 0x00, 0x00),   // push r15, r14, r12, rbx; sub rsp, 0xa8
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [RCE_WALK] = {0xe0672d5, 0x3d00, 0x7fbe7541b0a87910},    // the whole function
        [RCE_RUN] = {0xa0dabd3, 0x9e, 0x3e6636eea69c65af},       // the whole function
        [RCE_HEADING] = {0x124b66b0, 0xc0f, 0x42d3a43ad4f4cc80},
        [RCE_TEXT] = {0x1254e5fe, 0x40, 0xe03ab9769e9a46bd},
        [RCE_REACTOR] = {0x30110d0, 0xa0d, 0xbde6a9920fc9d64f},
        [RCE_VOTER] = {0x81490e9, 0x81d, 0x2581982a9e29ff08},
        [RCE_NAME] = {0x2c22942, 0x154, 0x0d5b748188eb99e9},
        [RCE_ROLE] = {0xf8018f0, 0x228, 0x03c462f8103e6622},
        [RCE_MEMBER] = {0xcce87d0, 0x25, 0xa6cfe2d3b6ce44e6},
        [RCE_READ] = {0xc845b20, 0x13, 0x03ed9f5220181ea1},
        [RCE_DROP] = {0x40ff, 0x49, 0x5a74cf62af833fb3},
        [RCE_SESSION] = {0xa403f53, 0x24e, 0x895464acc87c8939},
        [RCE_LINE] = {0x632cadc, 0x1f9, 0xdd85cc27e559cb61},
        [RCE_PIECE] = {0x2c72f79, 0x79, 0x7bd89e194f42cd7f},
        [RCE_LINE2] = {0x632c83f, 0x1f9, 0x2434ec068b8da103},
     },
     .start = {
        [RCE_WALK] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x05, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x5c8
        [RCE_RUN] = START(0x55, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x80, 0x00, 0x00, 0x00, 0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push rbp, r14, rsi, rdi, rbx; sub rsp, 0x80; lea rbp, [rsp + 0x80]
        [RCE_HEADING] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x01, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x1c8
        [RCE_TEXT] = START(0x55, 0x56, 0x48, 0x83, 0xec, 0x48, 0x48, 0x8d, 0x6c, 0x24, 0x40, 0x48, 0xc7, 0x45, 0x00, 0xfe, 0xff, 0xff, 0xff),   // push rbp, rsi; sub rsp, 0x48; lea rbp, [rsp + 0x40]; mov [rbp], -2
        [RCE_REACTOR] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x2b8
        [RCE_VOTER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x38, 0x02, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x238
        [RCE_NAME] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xf8, 0x00, 0x00, 0x00),   // push rbp, r15, r14, rsi, rdi, rbx; sub rsp, 0xf8
        [RCE_LINE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x98, 0x05, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x598
        [RCE_PIECE] = START(0x55, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x00, 0x00, 0x00, 0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push rbp, rsi, rdi, rbx; sub rsp, 0xd8; lea rbp, [rsp + 0x80]
        [RCE_LINE2] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x98, 0x05, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x598
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [RCE_WALK] = {0x107ae8a14, 0x2d7c, 0x0a47b53bb1c2dae1},  // the whole function
        [RCE_RUN] = {0x109225f94, 0xc4, 0xdd68a77d6388b701},     // the whole function
        [RCE_HEADING] = {0x10681c994, 0xa18, 0x68b31160684e59e2},
        [RCE_TEXT] = {0x1068107d0, 0x58, 0x2e8a2c033f30b4dc},
        [RCE_REACTOR] = {0x1022fa918, 0x7b8, 0x2b1cef6ecded8f8c},
        [RCE_VOTER] = {0x10654a5c0, 0x66c, 0x1d1f6416e812d528},
        [RCE_NAME] = {0x10665e094, 0x144, 0xba7a2e107c6bd866},
        [RCE_ROLE] = {0x10a79f544, 0x1f0, 0x92417dfd6a70c77c},
        [RCE_MEMBER] = {0x10e1600b4, 0x24, 0x30d6050e144f06d7},
        [RCE_READ] = {0x10bc73ac4, 0x10, 0xe4fc3e516754011e},
        [RCE_DROP] = {0x1022d0ab8, 0x5c, 0x13f8d2c88e1d50be},
        [RCE_SESSION] = {0x109586634, 0x1d4, 0xeee89fb428e8ed2b},
        [RCE_LINE] = {0x10384c738, 0x194, 0x75962e8270dcf397},
        [RCE_PIECE] = {0x10627fc70, 0xac, 0x9cfb3f171b8fc34c},
        [RCE_LINE2] = {0x10384c5a4, 0x194, 0xe4160f0986a1bbb2},
        [RCE_PIECE2] = {0x103a43840, 0xac, 0x324ae6d3e6dc21a8},
     },
     .start = {
        [RCE_WALK] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
        [RCE_RUN] = START(A64(0xd10203ff), A64(0xa90557f6), A64(0xa9064ff4), A64(0xa9077bfd)),    // sub sp, sp, #0x80; stp x22, x21 / x20, x19 / x29, x30
        [RCE_HEADING] = START(A64(0xd10703ff), A64(0x6d1523e9), A64(0xa9166ffc), A64(0xa91767fa)),   // sub sp, sp, #0x1c0; stp d9, d8 / x28, x27 / x26, x25
        [RCE_TEXT] = START(A64(0xd10103ff), A64(0xa9024ff4), A64(0xa9037bfd), A64(0x9100c3fd)),   // sub sp, sp, #0x40; stp x20, x19 / x29, x30; add x29, sp, #0x30
        [RCE_REACTOR] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
        [RCE_VOTER] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [RCE_NAME] = START(A64(0xd10483ff), A64(0xa90d6ffc), A64(0xa90e5ff8), A64(0xa90f57f6)),   // sub sp, sp, #0x120; stp x28, x27 / x24, x23 / x22, x21
        [RCE_LINE] = START(A64(0xa9bb67fa), A64(0xa9015ff8), A64(0xa90257f6), A64(0xa9034ff4)),   // stp x26, x25, [sp, #-0x50]!; stp x24, x23 / x22, x21 / x20, x19
        [RCE_PIECE] = START(A64(0xd10343ff), A64(0xa90a57f6), A64(0xa90b4ff4), A64(0xa90c7bfd)),   // sub sp, sp, #0xd0; stp x22, x21 / x20, x19 / x29, x30
        [RCE_LINE2] = START(A64(0xa9bb67fa), A64(0xa9015ff8), A64(0xa90257f6), A64(0xa9034ff4)),   // stp x26, x25, [sp, #-0x50]!; stp x24, x23 / x22, x21 / x20, x19
        [RCE_PIECE2] = START(A64(0xd10343ff), A64(0xa90a57f6), A64(0xa90b4ff4), A64(0xa90c7bfd)),   // sub sp, sp, #0xd0; stp x22, x21 / x20, x19 / x29, x30
     }},
#endif
    {0},
};
