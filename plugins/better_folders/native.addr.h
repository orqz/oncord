// SPDX-License-Identifier: GPL-3.0-or-later
// BetterFolders: what a click on a server folder runs.

// Phoenix saves the open folders in a store. The server list's Rail has a copy at +0x8a8, a
// HashSet<u64> of folder ids (hashbrown: control bytes at +0, bucket mask at +8, count at +0x18;
// the ids are the buckets below the control bytes).

// BF_CLICK, listener(closure, rail, event, cx), with &folder_id in the closure:
//   open = contains(&rail->open, *closure)
//   store = store_of(client(cx))               // store_of: lea rax, [x + 0x20]
//   flip(store, folder_id, open)               // set_open(store, id, !open), then analytics
//   reload(rail, cx); cx.notify()

// To find them: the folder drawer, the one function loading "rail-folder", calls contains(&rail +
// 0x8a8, &id). Of contains' callers, the listener is the small one that calls the rest; set_open is
// flip's first callee. macOS has two copies of the listener, both hooked. It's checked whole, which
// pins the offsets and callees.

enum { BF_CLICK, BF_CLIENT, BF_STORE, BF_SET_OPEN, BF_NFN, BF_CLICK2 = BF_NFN };
enum { BF_NDATA };

static const struct native_build BF_BUILDS[] = {
#if NATIVE_LINUX
    // folder drawer 0xcaa51af; contains 0x10c55585 (GOT); flip 0x17afa920;
    // reload 0xca8e0a6
    {"2.0.101989",
     .fn = {
        [BF_CLICK]    = {0xca6eed5,  0x69, 0xa9b785f71217c360},   // the whole listener
        [BF_CLIENT]   = {0xcab3be0,  0x40, 0xae72def289a039d3},
        [BF_STORE]    = {0xaec0150,  0x5,  0x52af1611a2d6b1d6},   // lea rax, [rdi + 0x20]; ret
        [BF_SET_OPEN] = {0x17afaab0, 0x40, 0x056e686f5dca62e2},
     },
     .start = {
        [BF_CLICK] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x50, 0x48, 0x89, 0xcb, 0x49, 0x89, 0xf6, 0x4c, 0x8b, 0x3f),   // push rbp, r15, r14, rbx, rax; mov rbx, rcx; mov r14, rsi; mov r15, [rdi]
     }},
#elif NATIVE_WINDOWS
    // folder drawer 0x26b9328; contains 0x798a519; flip 0xc6583a0; reload 0x26a16f8
    {"2.0.101989",
     .fn = {
        [BF_CLICK]    = {0x2681040, 0x62, 0x54a622f49b0e9859},    // the whole listener
        [BF_CLIENT]   = {0x265e0fd, 0x40, 0xd0a8704d79ecde5f},
        [BF_STORE]    = {0xa3cbf90, 0x5,  0x85cdf411bf8cff4c},    // lea rax, [rcx + 0x20]; ret
        [BF_SET_OPEN] = {0xc6584f0, 0x40, 0x8f0f488ae085403f},
     },
     .start = {
        [BF_CLICK] = START(0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xec, 0x28, 0x4c, 0x89, 0xce, 0x48, 0x89, 0xd7),   // push rsi, rdi, rbp, rbx; sub rsp, 0x28; mov rsi, r9; mov rdi, rdx
     }},
#elif NATIVE_MAC
    // folder drawer 0x101b8ef88; contains 0x106033c10; flip 0x10bb33390 (via
    // the branch island 0x107c19b9c); reload 0x101b824d0
    {"2.0.101989",
     .fn = {
        [BF_CLICK]    = {0x101b6e868, 0x68, 0x844546b57b1d3c38},  // the whole listener
        [BF_CLIENT]   = {0x101bec70c, 0x40, 0xed688581ce348aa2},
        [BF_STORE]    = {0x109567018, 0x8,  0x71e0d9b63650a972},  // add x0, x0, #0x20; ret
        [BF_SET_OPEN] = {0x10bb33514, 0x40, 0xdaabdad161dce75e},
        [BF_CLICK2]   = {0x101b7283c, 0x68, 0x86ebd902b70a48f0},  // the listener's twin
     },
     .start = {
        [BF_CLICK]  = START(A64(0xa9bd57f6), A64(0xa9014ff4), A64(0xa9027bfd), A64(0x910083fd)),   // stp x22, x21, [sp, #-0x30]!; stp x20, x19; stp x29, x30; add x29, sp, #0x20
        [BF_CLICK2] = START(A64(0xa9bd57f6), A64(0xa9014ff4), A64(0xa9027bfd), A64(0x910083fd)),
     }},
#endif
    {0},
};
