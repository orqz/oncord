// SPDX-License-Identifier: GPL-3.0-or-later
// MemberCount: the places above the member list and in a server icon's tooltip, and what the
// counts there are built from.

// MC_ROUTE, MC_TOP  see preload/native/member_list.h. Whole, for the offsets.
// MC_LIST           the member list's render, the one function loading "member-list-heading", which
//                   calls both. As far as the patch in it, and past it: "a thread is open: no invitation"
//                   becomes "ask anyway", and the hook on MC_TOP says no for it.
// MC_TIP            tip(out, &{.. +0x40 the server's id}, window, app) -> Option<AnyElement>: what stands
//                   under the name in a server icon's tooltip, None for nothing. The one function
//                   loading "INVITES_DISABLED_TOOLTIP" and "guild-tooltip-sort"; the last thing it
//                   does with `out` is one AnyElement or a 0. Whole, for the offset.
// MC_TEXT_NEW, MC_TEXT_ANY, MC_STYLE  for boxes.h: InAppNotices' TEXT_NEW, TEXT_INTO_ANY, STYLE_DEBUG
// MC_WAIT           Linux only: Poller::wait for redraw.h's tick, as call_timer's PANEL_WAIT

enum { MC_ROUTE, MC_TOP, MC_LIST, MC_TIP, MC_TEXT_NEW, MC_TEXT_ANY, MC_STYLE, MC_NFN, MC_WAIT = MC_NFN };
enum { MC_NDATA };

static const struct native_build MC_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [MC_ROUTE]    = {0xda9ed63,  0x1af,  0x0eac7c736834057c},   // the whole function
        [MC_TOP]      = {0xda9ef12,  0x722,  0x707a41f56517e01e},   // the whole function
        [MC_LIST]     = {0xdaa0e0a,  0x2a00, 0xa6225ac5c175bece},
        [MC_TIP]      = {0xca74ba4,  0xf50,  0xf60432b9068590e7},   // the whole function
        [MC_TEXT_NEW] = {0x152490c0, 0x180,  0x55590f5f35e99e17},   // the whole function
        [MC_TEXT_ANY] = {0x1571af90, 0x40,   0x087550e31632ce8c},
        [MC_STYLE]    = {0x167487b0, 0xab0,  0xa264eeeee4e02ccc},   // the whole function
        [MC_WAIT]     = {0x189ef94a, 0x40,   0x7f5fe6232d446847},
     },
     .start = {
        [MC_ROUTE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x38),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x38
        [MC_TOP] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x78, 0x03, 0x00, 0x00),   // ...; sub rsp, 0x378
        [MC_TIP] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x18, 0x07, 0x00, 0x00),   // ...; sub rsp, 0x718
        [MC_WAIT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp, r15, r14, rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
     },
     // cmp qword ptr [rsp + 0x90], 0; je -> jmp
     .patch = {{0xdaa3750, FROM(0x48, 0x83, 0xbc, 0x24, 0x90, 0x00, 0x00, 0x00, 0x00, 0x74, 0x0e),
                           TO(0x48, 0x83, 0xbc, 0x24, 0x90, 0x00, 0x00, 0x00, 0x00, 0xeb, 0x0e)}}},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [MC_ROUTE]    = {0xddec75c,  0x1a3,  0x47915670d0b0fae6},   // the whole function
        [MC_TOP]      = {0xddec933,  0x6a7,  0xe82c21ea511680ce},   // the whole function
        [MC_LIST]     = {0xddef36e,  0x3100, 0x08f98d5304d3c88a},
        [MC_TIP]      = {0x263c4a0,  0xf81,  0xfbe2ad4d3193f9d2},   // the whole function
        [MC_TEXT_NEW] = {0xb0ee790,  0x159,  0xef9df3ffb8fcd472},   // the whole function
        [MC_TEXT_ANY] = {0xb4b53a0,  0x40,   0x9aae3d5c6560257d},
        [MC_STYLE]    = {0xcfefa00,  0xb69,  0xe6d2a37fdbc22747},   // the whole function
     },
     .start = {
        [MC_ROUTE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x58),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x58
        [MC_TOP] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x98, 0x03, 0x00, 0x00),   // ...; sub rsp, 0x398
        [MC_TIP] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x68, 0x07, 0x00, 0x00),   // ...; sub rsp, 0x768
     },
     // cmp qword ptr [rbp + 0x1478], 0; je -> jmp
     .patch = {{0xddf23fe, FROM(0x48, 0x83, 0xbd, 0x78, 0x14, 0x00, 0x00, 0x00, 0x74, 0x0d),
                           TO(0x48, 0x83, 0xbd, 0x78, 0x14, 0x00, 0x00, 0x00, 0xeb, 0x0d)}}},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [MC_ROUTE]    = {0x102bba78c, 0x198,  0x80a3e0374674a81d},   // the whole function
        [MC_TOP]      = {0x102bba924, 0x624,  0xafccc72010a72fbe},   // the whole function
        [MC_LIST]     = {0x102bbc328, 0x39cc, 0x20afecfe4a9baafd},   // the whole function
        [MC_TIP]      = {0x101bd124c, 0xdf8,  0x95a9e5493a783e08},   // the whole function
        [MC_TEXT_NEW] = {0x109fafbf8, 0x134,  0x544e16941d994b9b},   // the whole function
        [MC_TEXT_ANY] = {0x10a2536a4, 0x40,   0x3788fdf466798796},
        [MC_STYLE]    = {0x10aa3e2fc, 0xa20,  0x775777af65181cea},   // the whole function
     },
     .start = {
        [MC_ROUTE] = START(A64(0xd10203ff), A64(0xa90367fa), A64(0xa9045ff8), A64(0xa90557f6)),   // sub sp, sp, #0x80; stp x26, x25 / x24, x23 / x22, x21
        [MC_TOP] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
        [MC_TIP] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // the same
     },
     // cbz x8, +0x44 -> b +0x44
     .patch = {{0x102bbe460, FROM(A64(0xb4000228)), TO(A64(0x14000011))}}},
#endif
    {0},
};
