// SPDX-License-Identifier: GPL-3.0-or-later
// BetterFolders: what a click on a server folder runs, and how wide the server list is.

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

// The second bar. rail.h has the rows for the list itself.

// BF_WIDTH    () -> f32: the server list's width in px at 100 %, by the density setting:
//               {64, 72, 80}[density(&key)]. Found as the small function that the root view, the user
//               panel and the list call; the root view makes that much room for the list. Checked
//               whole, which pins the key it loads and the table. It's replaced.
// BF_DENSITY  density(&key) -> u8
// BF_WIDE1..  where BF_WIDTH returns to when the caller wants all the room left of the channel list.
//             The others want the list itself, or take it off a width that includes it.
// BF_MOTION   (out {f32, f32, u8 moving, u8 open}, &id, open, window, app, location): how far a folder
//               has opened, on its way to `open`. The folder drawer calls it once, with "folder-motion".
// BF_NOTE     (out, window id, app, &folder id, &what BF_MOTION gave): the drawer calls it next. Keeps the
//               second f32, how visible the servers in it are, which they read when they're drawn
// BF_SETTLE   (window id, app, {&at rest, &folder id, &open}): and then this, to note that it has arrived
// BF_RELOAD   reload(rail, cx), what the click listener calls: draws the folders again
// BF_OVER     SpotifyControls' SC_IS_OVER, for mouse.h
// BF_STOP     (_, _, _, app): app.propagate_event = false, a listener that does nothing else

#include "../../preload/native/rail.h"

enum {
    BF_CLICK = RAIL_NFN,
    BF_CLIENT,
    BF_STORE,
    BF_SET_OPEN,
    BF_WIDTH,
    BF_DENSITY,
    BF_MOTION,
    BF_NOTE,
    BF_SETTLE,
    BF_RELOAD,
    BF_OVER,
    BF_STOP,
    BF_WIDE1,
    BF_WIDE2,
    BF_WIDE3,
    BF_WIDE4,
    BF_WIDE5,
    BF_WIDE6,
    BF_NFN,
    BF_CLICK2 = BF_NFN,   // macOS only
    BF_WAIT = BF_NFN,     // Linux only, RAIL_WAIT
};
enum { BF_NDATA };

static const struct native_build BF_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [RAIL_RENDER] = {0xca82a37, 0x2000, 0x930548c45a87bfb1},
        [RAIL_HEIGHT] = {0xcaa8cd8, 0x139, 0x42b1be69fdbba676},   // the whole function
        [RAIL_ITEM] = {0xca87cfe, 0x4000, 0x73936de4c64fcdac},
        [RAIL_SET] = {0x1442f4f9, 0x85, 0x1f80d88301731a25},   // the whole function
        [RAIL_STALE] = {0xca828ef, 0x148, 0x69ad2f8dd8823b3f},   // the whole function
        [RAIL_TEXT_NEW] = {0x152490c0, 0x180, 0x55590f5f35e99e17},   // the whole function
        [RAIL_TEXT_ANY] = {0x1571af90, 0x40, 0x087550e31632ce8c},
        [RAIL_STYLE] = {0x167487b0, 0xab0, 0xa264eeeee4e02ccc},   // the whole function
        [BF_CLICK]    = {0xca6eed5,  0x69, 0xa9b785f71217c360},   // the whole listener
        [BF_CLIENT]   = {0xcab3be0,  0x40, 0xae72def289a039d3},
        [BF_STORE]    = {0xaec0150,  0x5,  0x52af1611a2d6b1d6},   // lea rax, [rdi + 0x20]; ret
        [BF_SET_OPEN] = {0x17afaab0, 0x40, 0x056e686f5dca62e2},
        [BF_WIDTH] = {0x1444763f, 0x1f, 0x73cc89e6eba5def4},   // the whole function
        [BF_DENSITY] = {0x14def910, 0x40, 0x5de7504888d89ebb},
        [BF_MOTION] = {0xca4d132, 0x297, 0x06b2bacdc7152f3e},   // the whole function
        [BF_NOTE] = {0xca43338, 0xee, 0x2115d5047999d031},   // the whole function
        [BF_SETTLE] = {0xca447f4, 0x143, 0xe4c699312ca7963d},   // the whole function
        [BF_RELOAD] = {0xca8e0a6, 0x40, 0x80655d54dec67aa8},
        [BF_OVER] = {0x166b1a90, 0x40, 0xd34c5ec2bf8393e8},
        [BF_STOP] = {0xbb68d88, 0x8, 0x1f27040d12bbc77a},   // the whole function
        [BF_WIDE1] = {0x11d4e428, 0x10, 0x97ba6c6c0cc0832b},
        [BF_WIDE2] = {0x11d4e5b4, 0x10, 0x6f7e591ce2318b72},
        [BF_WIDE3] = {0x11d50124, 0x10, 0x2c73a7f9bfdd9c89},
        [BF_WIDE4] = {0x13f65219, 0x10, 0x5e169845bac02e2a},
        [BF_WIDE5] = {0x11e1a713, 0x10, 0xb36619be343f19c0},
        [BF_WIDE6] = {0x11e1c1d4, 0x10, 0xdc00fbae8c1357a5},
        [BF_WAIT] = {0x189ef94a, 0x40, 0x7f5fe6232d446847},
     },
     .start = {
        [RAIL_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x1000
        [RAIL_HEIGHT] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x10, 0x0f, 0x28, 0xc8),   // push r15, r14, r13, r12, rbx; sub rsp, 0x10; movaps xmm1, xmm0
        [RAIL_ITEM] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xad8
        [BF_WAIT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp, r15, r14, rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
        [BF_CLICK] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x50, 0x48, 0x89, 0xcb, 0x49, 0x89, 0xf6, 0x4c, 0x8b, 0x3f),   // push rbp, r15, r14, rbx, rax; mov rbx, rcx; mov r14, rsi; mov r15, [rdi]
        [BF_MOTION] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x98, 0x00, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x98
        [BF_NOTE] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x28, 0x01, 0x00, 0x00),   // push r15; push r14; push r12; push rbx; sub rsp, 0x128
        [BF_SETTLE] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x28, 0x01, 0x00, 0x00),   // push r15; push r14; push r12; push rbx; sub rsp, 0x128
     }},
    {"2.0.102170",
     .fn = {
        [RAIL_RENDER] = {0xca82d77, 0x2000, 0xd27d45fbb1e84688},
        [RAIL_HEIGHT] = {0xcaa9018, 0x139, 0xf50e73c2e4455711},   // the whole function
        [RAIL_ITEM] = {0xca8803e, 0x4000, 0xeae3e5d1f783d53f},
        [RAIL_SET] = {0x1442f839, 0x85, 0x25fe76a52d11ece6},   // the whole function
        [RAIL_STALE] = {0xca82c2f, 0x148, 0x3dbc382a5281b985},   // the whole function
        [RAIL_TEXT_NEW] = {0x15249400, 0x180, 0xcb8e6179f3f22366},   // the whole function
        [RAIL_TEXT_ANY] = {0x1571b2d0, 0x40, 0x1d5fb18c6034bbfe},
        [RAIL_STYLE] = {0x16748af0, 0xab0, 0xd058a45804870bfa},   // the whole function
        [BF_CLICK]    = {0xca6f215,  0x69, 0x40ae5925ff67d400},   // the whole listener
        [BF_CLIENT]   = {0xcab3f20,  0x40, 0x7ccf194063457e7b},
        [BF_STORE]    = {0xaec0490,  0x5,  0x52af1611a2d6b1d6},   // lea rax, [rdi + 0x20]; ret
        [BF_SET_OPEN] = {0x17afafe0, 0x40, 0x4abb4a87c7702d32},
        [BF_WIDTH] = {0x1444797f, 0x1f, 0x0905137fcf00cbc7},   // the whole function
        [BF_DENSITY] = {0x14defc50, 0x40, 0xde2dcc1e9ee96493},
        [BF_MOTION] = {0xca4d472, 0x297, 0xfcb34b1204c09d35},   // the whole function
        [BF_NOTE] = {0xca43678, 0xee, 0x5140a253be9ee960},   // the whole function
        [BF_SETTLE] = {0xca44b34, 0x143, 0x4154f2d89a3a42b6},   // the whole function
        [BF_RELOAD] = {0xca8e3e6, 0x40, 0x69a1651d6b234c62},
        [BF_OVER] = {0x166b1dd0, 0x40, 0xd34c5ec2bf8393e8},
        [BF_STOP] = {0xbb690c8, 0x8, 0x1f27040d12bbc77a},   // the whole function
        [BF_WIDE1] = {0x11d4e768, 0x10, 0x8e117c82b7d46e59},
        [BF_WIDE2] = {0x11d4e8f4, 0x10, 0x7595be0756599ff7},
        [BF_WIDE3] = {0x11d50464, 0x10, 0x2c73a7f9bfdd9c89},
        [BF_WIDE4] = {0x13f65559, 0x10, 0xedc49f2695cec2c0},
        [BF_WIDE5] = {0x11e1aa53, 0x10, 0xb36619be343f19c0},
        [BF_WIDE6] = {0x11e1c514, 0x10, 0xdc00fbae8c1357a5},
        [BF_WAIT] = {0x189efe6a, 0x40, 0x8606e28c191b5e47},
     },
     .start = {
        [RAIL_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x1000
        [RAIL_HEIGHT] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x10, 0x0f, 0x28, 0xc8),   // push r15, r14, r13, r12, rbx; sub rsp, 0x10; movaps xmm1, xmm0
        [RAIL_ITEM] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xad8
        [BF_WAIT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp, r15, r14, rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
        [BF_CLICK] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x50, 0x48, 0x89, 0xcb, 0x49, 0x89, 0xf6, 0x4c, 0x8b, 0x3f),   // push rbp, r15, r14, rbx, rax; mov rbx, rcx; mov r14, rsi; mov r15, [rdi]
        [BF_MOTION] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x98, 0x00, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x98
        [BF_NOTE] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x28, 0x01, 0x00, 0x00),   // push r15; push r14; push r12; push rbx; sub rsp, 0x128
        [BF_SETTLE] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x28, 0x01, 0x00, 0x00),   // push r15; push r14; push r12; push rbx; sub rsp, 0x128
     }},
    {"2.0.102204",
     .fn = {
        [RAIL_RENDER] = {0xca84d37, 0x2000, 0xb279fd07bc108408},
        [RAIL_HEIGHT] = {0xcaaafd8, 0x139, 0xfbcdac8aa2558c07},   // the whole function
        [RAIL_ITEM] = {0xca89ffe, 0x4000, 0xc33cf415c81dbe91},
        [RAIL_SET] = {0x14438eb9, 0x85, 0x0b4af6fd14511a6e},   // the whole function
        [RAIL_STALE] = {0xca84bef, 0x148, 0xc9826c7677b6e382},   // the whole function
        [RAIL_TEXT_NEW] = {0x15252a50, 0x180, 0x959ed3a7258fce61},   // the whole function
        [RAIL_TEXT_ANY] = {0x15724920, 0x40, 0xbda7488934f47106},
        [RAIL_STYLE] = {0x16752130, 0xab0, 0xa5b7d1799c82c9d4},   // the whole function
        [BF_CLICK]    = {0xca711d5,  0x69, 0x0bf60a4d07523a61},   // the whole listener
        [BF_CLIENT]   = {0xcab5ee0,  0x40, 0xbdc1bf7997840e43},
        [BF_STORE]    = {0xaec2450,  0x5,  0x52af1611a2d6b1d6},   // lea rax, [rdi + 0x20]; ret
        [BF_SET_OPEN] = {0x17b04620, 0x40, 0x873d8f11900a292e},
        [BF_WIDTH] = {0x14450fff, 0x1f, 0xe0316a3159f58b60},   // the whole function
        [BF_DENSITY] = {0x14df92a0, 0x40, 0x3e2fb3481f5ec7aa},
        [BF_MOTION] = {0xca4f432, 0x297, 0xa3d2c8221228769c},   // the whole function
        [BF_NOTE] = {0xca45638, 0xee, 0x80737c1b93f9a239},   // the whole function
        [BF_SETTLE] = {0xca46af4, 0x143, 0xf94dfedca1b962be},   // the whole function
        [BF_RELOAD] = {0xca903a6, 0x40, 0xcbb7b78cb1554fa8},
        [BF_OVER] = {0x166bb410, 0x40, 0xd34c5ec2bf8393e8},
        [BF_STOP] = {0xbb6b088, 0x8, 0x1f27040d12bbc77a},   // the whole function
        [BF_WIDE1] = {0x11d54aa8, 0x10, 0x5f71b4832ed7cb81},
        [BF_WIDE2] = {0x11d54c34, 0x10, 0x7eefc605a9ab558f},
        [BF_WIDE3] = {0x11d567a4, 0x10, 0x2c73a7f9bfdd9c89},
        [BF_WIDE4] = {0x13f6ebd9, 0x10, 0x092cddab30055925},
        [BF_WIDE5] = {0x11e20d93, 0x10, 0xb36619be343f19c0},
        [BF_WIDE6] = {0x11e22854, 0x10, 0xdc00fbae8c1357a5},
        [BF_WAIT] = {0x189f94aa, 0x40, 0xad12dfb8e3576917},
     },
     .start = {
        [RAIL_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x1000
        [RAIL_HEIGHT] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x10, 0x0f, 0x28, 0xc8),   // push r15, r14, r13, r12, rbx; sub rsp, 0x10; movaps xmm1, xmm0
        [RAIL_ITEM] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x0a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xad8
        [BF_WAIT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp, r15, r14, rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
        [BF_CLICK] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x50, 0x48, 0x89, 0xcb, 0x49, 0x89, 0xf6, 0x4c, 0x8b, 0x3f),   // push rbp, r15, r14, rbx, rax; mov rbx, rcx; mov r14, rsi; mov r15, [rdi]
        [BF_MOTION] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x98, 0x00, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x98
        [BF_NOTE] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x28, 0x01, 0x00, 0x00),   // push r15; push r14; push r12; push rbx; sub rsp, 0x128
        [BF_SETTLE] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x28, 0x01, 0x00, 0x00),   // push r15; push r14; push r12; push rbx; sub rsp, 0x128
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [RAIL_RENDER] = {0x268e7e4, 0x2000, 0xf2808fad2f4b116c},
        [RAIL_HEIGHT] = {0x2651164, 0x107, 0xb6d975fd769226f3},   // the whole function
        [RAIL_ITEM] = {0x2696e8b, 0x4000, 0xa3bbde01c223c546},
        [RAIL_SET] = {0xdae8bcc, 0x8c, 0xbbaba3590c98f9f4},   // the whole function
        [RAIL_STALE] = {0x268e6ac, 0x138, 0x394125aae655fee6},   // the whole function
        [RAIL_TEXT_NEW] = {0xb0ee790, 0x159, 0xef9df3ffb8fcd472},   // the whole function
        [RAIL_TEXT_ANY] = {0xb4b53a0, 0x40, 0x9aae3d5c6560257d},
        [RAIL_STYLE] = {0xcfefa00, 0xb69, 0xe6d2a37fdbc22747},   // the whole function
        [BF_CLICK]    = {0x2681040, 0x62, 0x54a622f49b0e9859},    // the whole listener
        [BF_CLIENT]   = {0x265e0fd, 0x40, 0xd0a8704d79ecde5f},
        [BF_STORE]    = {0xa3cbf90, 0x5,  0x85cdf411bf8cff4c},    // lea rax, [rcx + 0x20]; ret
        [BF_SET_OPEN] = {0xc6584f0, 0x40, 0x8f0f488ae085403f},
        [BF_WIDTH] = {0xdaf745d, 0x24, 0x257eb09cac137335},   // the whole function
        [BF_DENSITY] = {0xae6dcd0, 0x40, 0x99c96dd08c638e04},
        [BF_MOTION] = {0x26770a5, 0x278, 0x925ddc8d1ee54210},   // the whole function
        [BF_NOTE] = {0x266ebf3, 0xd3, 0x5b2972c6d3f7638c},   // the whole function
        [BF_SETTLE] = {0x2670731, 0x11e, 0x802313cdce81b977},   // the whole function
        [BF_RELOAD] = {0x26a16f8, 0x40, 0xec08fcc2edadff34},
        [BF_OVER] = {0xb92d100, 0x40, 0x87ed6db97624f657},
        [BF_STOP] = {0x107e170, 0x9, 0xc366344d728de2cb},   // the whole function
        [BF_WIDE1] = {0x89c64a1, 0x10, 0x5b6bfa1d0b4249a5},
        [BF_WIDE2] = {0x89c665f, 0x10, 0xc74fcba7e57d6b19},
        [BF_WIDE3] = {0x89c8449, 0x10, 0xc1ae5496a620e8da},
        [BF_WIDE4] = {0xa0520db, 0x10, 0x00d1d3a0fb520f6f},
        [BF_WIDE5] = {0x8d58633, 0x10, 0xff4f2fa5133d802a},
        [BF_WIDE6] = {0x8d5ab84, 0x10, 0x53000d4ddb02531f},
     },
     .start = {
        [RAIL_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0x28, 0x1a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; mov eax, 0x1a28
        [RAIL_HEIGHT] = START(0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x40, 0x0f, 0x29, 0x7c, 0x24, 0x30, 0x0f, 0x29, 0x74, 0x24, 0x20),   // push rsi, rdi, rbx; sub rsp, 0x40; movaps [rsp + 0x30], xmm7; movaps [rsp + 0x20], xmm6
        [RAIL_ITEM] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x0b, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xbd8
        [BF_CLICK] = START(0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xec, 0x28, 0x4c, 0x89, 0xce, 0x48, 0x89, 0xd7),   // push rsi, rdi, rbp, rbx; sub rsp, 0x28; mov rsi, r9; mov rdi, rdx
        [BF_MOTION] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xf8, 0x00, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; sub rsp, 0xf8
        [BF_NOTE] = START(0x55, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x58, 0x01, 0x00, 0x00, 0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push rbp; push rsi; push rdi; push rbx; sub rsp, 0x158; lea rbp, [rsp + 0x80]
        [BF_SETTLE] = START(0x55, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x58, 0x01, 0x00, 0x00, 0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push rbp; push rsi; push rdi; push rbx; sub rsp, 0x158; lea rbp, [rsp + 0x80]
     }},
    {"2.0.102170",
     .fn = {
        [RAIL_RENDER] = {0x268e7e4, 0x2000, 0x7a883b5bd72f460e},
        [RAIL_HEIGHT] = {0x2651164, 0x107, 0xfc3e03266e2e6812},   // the whole function
        [RAIL_ITEM] = {0x2696e8b, 0x4000, 0x845ab5167887d20c},
        [RAIL_SET] = {0xdaf34ac, 0x8c, 0x9c7a15f62478db3e},   // the whole function
        [RAIL_STALE] = {0x268e6ac, 0x138, 0xa50bda0b894466bb},   // the whole function
        [RAIL_TEXT_NEW] = {0xb0ee790, 0x159, 0x617700eb9decff53},   // the whole function
        [RAIL_TEXT_ANY] = {0xb4b53a0, 0x40, 0xb79bd9113c04f9b5},
        [RAIL_STYLE] = {0xcff1770, 0xb69, 0xd468e4f7265dcfe5},   // the whole function
        [BF_CLICK]    = {0x2681040, 0x62, 0xb6607d241dc261ed},    // the whole listener
        [BF_CLIENT]   = {0x265e0fd, 0x40, 0xb30b265e62fc6bbf},
        [BF_STORE]    = {0xa3cbf90, 0x5,  0x85cdf411bf8cff4c},    // lea rax, [rcx + 0x20]; ret
        [BF_SET_OPEN] = {0xc65a1a0, 0x40, 0x3b657cd06959fca9},
        [BF_WIDTH] = {0xdb01d3d, 0x24, 0x9be6063aa1ef40a3},   // the whole function
        [BF_DENSITY] = {0xae6dcd0, 0x40, 0x14a26ca2c6b34305},
        [BF_MOTION] = {0x26770a5, 0x278, 0x8510bb15fcc1faa1},   // the whole function
        [BF_NOTE] = {0x266ebf3, 0xd3, 0xf0f27d3b134df531},   // the whole function
        [BF_SETTLE] = {0x2670731, 0x11e, 0x49fc5674722e3fdf},   // the whole function
        [BF_RELOAD] = {0x26a16f8, 0x40, 0x484b356dddfcf001},
        [BF_OVER] = {0xb92d100, 0x40, 0x87ed6db97624f657},
        [BF_STOP] = {0x107e170, 0x9, 0xc366344d728de2cb},   // the whole function
        [BF_WIDE1] = {0x89c64a1, 0x10, 0x5b6c0a1d0b4264d5},
        [BF_WIDE2] = {0x89c665f, 0x10, 0xc7865ba7e5abef39},
        [BF_WIDE3] = {0x89c8449, 0x10, 0xc1ae5496a620e8da},
        [BF_WIDE4] = {0xa0520db, 0x10, 0x002ec3a0fac792ef},
        [BF_WIDE5] = {0x8d58633, 0x10, 0xff4f2fa5133d802a},
        [BF_WIDE6] = {0x8d5ab84, 0x10, 0x53000d4ddb02531f},
     },
     .start = {
        [RAIL_RENDER] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0x28, 0x1a, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; mov eax, 0x1a28
        [RAIL_HEIGHT] = START(0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x40, 0x0f, 0x29, 0x7c, 0x24, 0x30, 0x0f, 0x29, 0x74, 0x24, 0x20),   // push rsi, rdi, rbx; sub rsp, 0x40; movaps [rsp + 0x30], xmm7; movaps [rsp + 0x20], xmm6
        [RAIL_ITEM] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x0b, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xbd8
        [BF_CLICK] = START(0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xec, 0x28, 0x4c, 0x89, 0xce, 0x48, 0x89, 0xd7),   // push rsi, rdi, rbp, rbx; sub rsp, 0x28; mov rsi, r9; mov rdi, rdx
        [BF_MOTION] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xf8, 0x00, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; sub rsp, 0xf8
        [BF_NOTE] = START(0x55, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x58, 0x01, 0x00, 0x00, 0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push rbp; push rsi; push rdi; push rbx; sub rsp, 0x158; lea rbp, [rsp + 0x80]
        [BF_SETTLE] = START(0x55, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x58, 0x01, 0x00, 0x00, 0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push rbp; push rsi; push rdi; push rbx; sub rsp, 0x158; lea rbp, [rsp + 0x80]
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [RAIL_RENDER] = {0x101b790dc, 0x2000, 0xef07c501f90865e6},
        [RAIL_HEIGHT] = {0x101be2c0c, 0x140, 0x0600cc9182f99597},   // the whole function
        [RAIL_ITEM] = {0x101b7cddc, 0x4000, 0xb21e5adb126f7948},
        [RAIL_SET] = {0x1094b4ce4, 0xb8, 0xeab5945ad335f2d1},   // the whole function
        [RAIL_STALE] = {0x101b78fd4, 0x108, 0x58e783d7ce48ead1},   // the whole function
        [RAIL_TEXT_NEW] = {0x109fafbf8, 0x134, 0x544e16941d994b9b},   // the whole function
        [RAIL_TEXT_ANY] = {0x10a2536a4, 0x40, 0x3788fdf466798796},
        [RAIL_STYLE] = {0x10aa3e2fc, 0xa20, 0x775777af65181cea},   // the whole function
        [BF_CLICK]    = {0x101b6e868, 0x68, 0x844546b57b1d3c38},  // the whole listener
        [BF_CLIENT]   = {0x101bec70c, 0x40, 0xed688581ce348aa2},
        [BF_STORE]    = {0x109567018, 0x8,  0x71e0d9b63650a972},  // add x0, x0, #0x20; ret
        [BF_SET_OPEN] = {0x10bb33514, 0x40, 0xdaabdad161dce75e},
        [BF_CLICK2]   = {0x101b7283c, 0x68, 0x86ebd902b70a48f0},  // the listener's twin
        [BF_WIDTH] = {0x1094c178c, 0x2c, 0x47665b3d5d7a4c74},   // the whole function
        [BF_DENSITY] = {0x109c68880, 0x40, 0x576562baf53026b9},
        [BF_MOTION] = {0x101b67788, 0x294, 0x85c7b4e7ad3214ab},   // the whole function
        [BF_NOTE] = {0x101b616fc, 0x124, 0x46418495212bd851},   // the whole function
        [BF_SETTLE] = {0x101b62ba8, 0x16c, 0xef6a8a4a0ae9f1a8},   // the whole function
        [BF_RELOAD] = {0x101b824d0, 0x40, 0x228c8b5449633d6d},
        [BF_OVER] = {0x10a9edc3c, 0x40, 0x209a5d65c397bf9a},
        [BF_STOP] = {0x100c20408, 0x8, 0xf8823bb2d702634a},   // the whole function
        [BF_WIDE1] = {0x106f9c114, 0x10, 0x82e3abcc56a79259},
        [BF_WIDE2] = {0x106f9c23c, 0x10, 0x52bc0625fbce5098},
        [BF_WIDE3] = {0x106f9d804, 0x10, 0xdd42c9f018e2da55},
        [BF_WIDE4] = {0x1091c4f20, 0x10, 0xa45a01332d2cad60},
        [BF_WIDE5] = {0x107243b58, 0x10, 0xe57e5fee94f99196},
        [BF_WIDE6] = {0x10724517c, 0x10, 0x28d8933f8e509c97},
     },
     .start = {
        [RAIL_RENDER] = START(A64(0x6db82beb), A64(0x6d0123e9), A64(0xa9026ffc), A64(0xa90367fa)),   // stp d11, d10, [sp, #-0x80]!; stp d9, d8 / x28, x27 / x26, x25
        [RAIL_HEIGHT] = START(A64(0x6dba2beb), A64(0x6d0123e9), A64(0xa9025ff8), A64(0xa90357f6)),   // stp d11, d10, [sp, #-0x60]!; stp d9, d8 / x24, x23 / x22, x21
        [RAIL_ITEM] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [BF_CLICK]  = START(A64(0xa9bd57f6), A64(0xa9014ff4), A64(0xa9027bfd), A64(0x910083fd)),   // stp x22, x21, [sp, #-0x30]!; stp x20, x19; stp x29, x30; add x29, sp, #0x20
        [BF_CLICK2] = START(A64(0xa9bd57f6), A64(0xa9014ff4), A64(0xa9027bfd), A64(0x910083fd)),
        [BF_MOTION] = START(A64(0xd10443ff), A64(0x6d0a23e9), A64(0xa90b6ffc), A64(0xa90c67fa)),   // sub sp, sp, #0x110; stp d9, d8, [sp, #0xa0]; stp x28, x27, [sp, #0xb0]; stp x26, x25, [sp, #0xc0]
        [BF_NOTE] = START(A64(0xd105c3ff), A64(0xa9136ffc), A64(0xa91457f6), A64(0xa9154ff4)),   // sub sp, sp, #0x170; stp x28, x27, [sp, #0x130]; stp x22, x21, [sp, #0x140]; stp x20, x19, [sp, #0x150]
        [BF_SETTLE] = START(A64(0xd10583ff), A64(0xa91357f6), A64(0xa9144ff4), A64(0xa9157bfd)),   // sub sp, sp, #0x160; stp x22, x21, [sp, #0x130]; stp x20, x19, [sp, #0x140]; stp x29, x30, [sp, #0x150]
     }},
    {"2.0.102170",
     .fn = {
        [RAIL_RENDER] = {0x101b790dc, 0x2000, 0xa22fa0655c59c5ad},
        [RAIL_HEIGHT] = {0x101be2c0c, 0x140, 0x9178a75e43e618b7},   // the whole function
        [RAIL_ITEM] = {0x101b7cddc, 0x4000, 0x4c49013b97c65562},
        [RAIL_SET] = {0x1094b4ce4, 0xb8, 0xeab5945ad335f2d1},   // the whole function
        [RAIL_STALE] = {0x101b78fd4, 0x108, 0x58e783d7ce48ead1},   // the whole function
        [RAIL_TEXT_NEW] = {0x109fafbf8, 0x134, 0xfe081d1243915a08},   // the whole function
        [RAIL_TEXT_ANY] = {0x10a2536a4, 0x40, 0xb03a143ae556de33},
        [RAIL_STYLE] = {0x10aa3e2fc, 0xa20, 0xf579aacef6e596c8},   // the whole function
        [BF_CLICK]    = {0x101b6e868, 0x68, 0x844546b57b1d3c38},  // the whole listener
        [BF_CLIENT]   = {0x101bec70c, 0x40, 0xa3856d51721cf6cb},
        [BF_STORE]    = {0x109567018, 0x8,  0x71e0d9b63650a972},  // add x0, x0, #0x20; ret
        [BF_SET_OPEN] = {0x10bb33394, 0x40, 0xdaabdad161dce75e},
        [BF_CLICK2]   = {0x101b7283c, 0x68, 0x86ebd902b70a48f0},  // the listener's twin
        [BF_WIDTH] = {0x1094c178c, 0x2c, 0x901fc5f799b39e84},   // the whole function
        [BF_DENSITY] = {0x109c68880, 0x40, 0xf6eaa3ff380aa008},
        [BF_MOTION] = {0x101b67788, 0x294, 0xea707c648da0a8c6},   // the whole function
        [BF_NOTE] = {0x101b616fc, 0x124, 0xca7e5d093e765f46},   // the whole function
        [BF_SETTLE] = {0x101b62ba8, 0x16c, 0x07a3a60243914914},   // the whole function
        [BF_RELOAD] = {0x101b824d0, 0x40, 0x228c8b5449633d6d},
        [BF_OVER] = {0x10a9edc3c, 0x40, 0x209a5d65c397bf9a},
        [BF_STOP] = {0x100c20408, 0x8, 0xf8823bb2d702634a},   // the whole function
        [BF_WIDE1] = {0x106f9c114, 0x10, 0x82e3abcc56a79259},
        [BF_WIDE2] = {0x106f9c23c, 0x10, 0x52bc0625fbce5098},
        [BF_WIDE3] = {0x106f9d804, 0x10, 0xdd42c9f018e2da55},
        [BF_WIDE4] = {0x1091c4f20, 0x10, 0xa45a01332d2cad60},
        [BF_WIDE5] = {0x107243b58, 0x10, 0xe57e5fee94f99196},
        [BF_WIDE6] = {0x10724517c, 0x10, 0x28d8933f8e509c97},
     },
     .start = {
        [RAIL_RENDER] = START(A64(0x6db82beb), A64(0x6d0123e9), A64(0xa9026ffc), A64(0xa90367fa)),   // stp d11, d10, [sp, #-0x80]!; stp d9, d8 / x28, x27 / x26, x25
        [RAIL_HEIGHT] = START(A64(0x6dba2beb), A64(0x6d0123e9), A64(0xa9025ff8), A64(0xa90357f6)),   // stp d11, d10, [sp, #-0x60]!; stp d9, d8 / x24, x23 / x22, x21
        [RAIL_ITEM] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27 / x26, x25 / x24, x23
        [BF_CLICK]  = START(A64(0xa9bd57f6), A64(0xa9014ff4), A64(0xa9027bfd), A64(0x910083fd)),   // stp x22, x21, [sp, #-0x30]!; stp x20, x19; stp x29, x30; add x29, sp, #0x20
        [BF_CLICK2] = START(A64(0xa9bd57f6), A64(0xa9014ff4), A64(0xa9027bfd), A64(0x910083fd)),
        [BF_MOTION] = START(A64(0xd10443ff), A64(0x6d0a23e9), A64(0xa90b6ffc), A64(0xa90c67fa)),   // sub sp, sp, #0x110; stp d9, d8, [sp, #0xa0]; stp x28, x27, [sp, #0xb0]; stp x26, x25, [sp, #0xc0]
        [BF_NOTE] = START(A64(0xd105c3ff), A64(0xa9136ffc), A64(0xa91457f6), A64(0xa9154ff4)),   // sub sp, sp, #0x170; stp x28, x27, [sp, #0x130]; stp x22, x21, [sp, #0x140]; stp x20, x19, [sp, #0x150]
        [BF_SETTLE] = START(A64(0xd10583ff), A64(0xa91357f6), A64(0xa9144ff4), A64(0xa9157bfd)),   // sub sp, sp, #0x160; stp x22, x21, [sp, #0x130]; stp x20, x19, [sp, #0x140]; stp x29, x30, [sp, #0x150]
     }},
#endif
    {0},
};
