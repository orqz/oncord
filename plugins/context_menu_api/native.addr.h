// SPDX-License-Identifier: GPL-3.0-or-later
// ContextMenuAPI: where Phoenix builds the menus of a person, a server, a role and a group chat.
// Which functions to look for came from Sunbird's and phoecord's menu locators (facts only).

// Several of these are shared with other menus, so rows go in only when the call came from one of
// the CMD_*_SITE call instructions (checked byte for byte; the return address is right after). On
// arm64 every hooked function returns through x8 and takes the rest in x0 on.

// The person's menu (a member, an avatar or a name in chat, a voice user, a DM):
// CM_USER   entry(out, user: u64, server: Option<u64> as (tag, id), input: &_, cx, vtable): the one
//           caller of the builder that loads "GuildUserContextMenu" and "DMUserContextMenu"
// CM_ROWS   fn(out, &Vec<MenuItem>), length at +0x10: makes the menu Phoenix draws. Shared, hence
//           CMD_USER_SITE and CMD_DM_SITE.
// CM_PROPS, CM_WITH_ID, CM_WITH_ICON, CM_GROW, CM_CORE, CM_SUBNEW  MenuItem's functions, see
//     message_menu_api/native.addr.h

// The server's menu. Its rows are another type, 0x4b0 bytes each, with a string id:
// CM_SROWS   fn(out, &Vec<Row>): what its builder (loading "mark-guild-read" and "MOVE_TO_MENU")
//            ends on. A row whose first word is 4 is a separator. Shared, hence CMD_SERVER_SITE
//            (Windows has the builder's tail twice: CMD_SERVER_SITE2).
// CM_SNEW    Row::new(out, id: *const u8, len, label: &SharedString); copies the label
// CM_SGROW   RawVec<Row>::grow_one
// CM_SELECT  the menu's Rc<dyn Fn> for a row's click handler: select(out, &server_id, &id) writes
//            [0, Rc, vtable]. A short id is inline: the length, then the text.
// CM_SBUILD  the builder: build(out, &_, server: u64, flag, _), hooked to keep the server id while
//            it runs

// CM_SSUB    its other Rc<dyn Fn>: submenu(out, &self, _, id: *const u8, len) -> Vec<Row>, the
//            submenu of the row with that id ("mute-guild"; a jump table on the length)
// CMD_SUBMENU_FLAG  sets the byte at a row's +0x49f: it has a submenu. "Mute Server" and the others that also do
//                   something on a click have +0x4a4 set too; "Move to..." doesn't, and a click opens its submenu.

// The role's menu, optional (entries past CM_NFN / CMD_NDATA). Its rows are MenuItems:
// CM_RMENU     a mention's builder: build(out: &mut Option<Vec>, server: Option<u64> as (tag, id),
//              role: u64, _, _, _). None is a first word of -1. The one function loading
//              "ROLE_MENTION_OPEN_IN_SERVER_SETTINGS".
// CM_RPROFILE  the profile's role-click closure, call(&self, ...) with self -> &Option<&u64>: the
//              role's id, read before the closure takes it. The one caller of the profile crate's
//              "Copy Role ID" label maker.
// CM_RDEPLOY   what that closure ends on: deploy(cx, &title, &mut Vec<MenuItem>, &_, x: f32, y:
//              f32); on Windows x, y come before the Vec. Shared, hence CMD_RPROFILE_SITE.

// The group chat's menu, optional too:
// CM_GMENU  build(out: &mut Vec<MenuItem>, channel: u64, cx): the one function that loads
//           "EDIT_GDM", "INSTANT_INVITES", "LEAVE_GROUP_DM" and "COPY_ID_CHANNEL". No code calls it
//           directly: it's at +0x38 of a table of nine functions its crate registers.

// CM_VIEWER  Phoenix's picture viewer, optional (preload/native/viewer.h says what it takes). The one function that
//            loads both "user_profile_avatar" and "user_profile_widget_clip"; both functions whole.
// CM_VIEWER_MAP  makes the map its wrapper for a message's pictures gives it (the wrapper sets the target's first word
//            to 0x8000000000000002)

enum { CM_USER, CM_ROWS, CM_PROPS, CM_WITH_ID, CM_WITH_ICON, CM_GROW, CM_CORE, CM_SUBNEW,
       CM_SROWS, CM_SNEW, CM_SGROW, CM_SELECT, CM_SBUILD, CM_SSUB, CM_NFN,
       CM_RMENU = CM_NFN, CM_RPROFILE, CM_RDEPLOY, CM_GMENU, CM_VIEWER, CM_VIEWER_MAP };
enum { CMD_USER_SITE, CMD_DM_SITE, CMD_SERVER_SITE, CMD_SUBMENU_FLAG, CMD_NDATA,
       CMD_SERVER_SITE2 = CMD_NDATA, CMD_RPROFILE_SITE };

static const struct native_build CM_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [CM_USER]      = {0xbd844b7,  0x40,  0xf3e616d500f76478},
        [CM_ROWS]      = {0x13f695fc, 0x40,  0x60da01beb42e1e37},
        [CM_PROPS]     = {0x1403dba6, 0x40,  0xa56e3d62f3087d4c},
        [CM_WITH_ID]   = {0x11ac6b76, 0x40,  0x2cced85db0a2aab0},
        [CM_WITH_ICON] = {0x11d9f621, 0x40,  0xd99bb5672905e436},
        [CM_GROW]      = {0x11da5fa0, 0x40,  0x931a92c5f0dc6fb6},
        [CM_CORE]      = {0xe731fed,  0x8f,  0x2885f936bae9ac46},   // whole
        [CM_SUBNEW]    = {0xe730700,  0x91,  0x4adc1c9314e227b8},   // whole
        [CM_SROWS]     = {0x102b3857, 0x40,  0xd3a77664e3db8091},
        [CM_SNEW]      = {0x1434e36f, 0x19c, 0xa6329e4362e60219},   // whole
        [CM_SGROW]     = {0x1070bb40, 0x40,  0x9f6c7f0280182048},
        [CM_SELECT]    = {0xdb4bf05,  0x45,  0xbb3a0a08d72760ef},   // whole
        [CM_SBUILD]    = {0x102b48c2, 0x40,  0x47093a6c3cb91957},
        [CM_SSUB]      = {0x102b6253, 0x40,  0x38e57cb8339754ee},
        [CM_RMENU]     = {0xfe36f43,  0x40,  0x5a7cc11730d18495},
        [CM_RPROFILE]  = {0xbb994d3,  0x40,  0x0671cb794d9f4ce0},
        [CM_RDEPLOY]   = {0xbafe4c2,  0x40,  0x6c6856b913ecb9c1},
        [CM_GMENU]     = {0xce00c86,  0x40,  0xcd3bca29dd8b7899},
        [CM_VIEWER]    = {0xf8a6098,  0x55d, 0xe557a5eb3e837604},
        [CM_VIEWER_MAP] = {0xf8b82b7,  0x92,  0x24993ed6dbe18004},
     },
     .start = {
        [CM_USER]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x02, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x2d8
        [CM_ROWS]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x88, 0x04, 0x00, 0x00),   // ... sub rsp, 0x488
        [CM_SROWS]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x48, 0x0e, 0x00, 0x00),   // ... sub rsp, 0xe48
        [CM_SELECT] = START(0x53, 0x48, 0x83, 0xec, 0x20, 0x48, 0x89, 0xfb, 0x48, 0x8b, 0x06, 0x48, 0x89, 0xe7),   // push rbx; sub rsp, 0x20; mov rbx, rdi; mov rax, qword ptr [rsi]; mov rdi, rsp
        [CM_SBUILD] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // ... sub rsp, 0x1000
        [CM_SSUB]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x78, 0x0e, 0x00, 0x00),   // ... sub rsp, 0xe78
        [CM_RMENU]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xf8, 0x02, 0x00, 0x00),   // ... sub rsp, 0x2f8
        [CM_RPROFILE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x78, 0x02, 0x00, 0x00),   // ... sub rsp, 0x278
        [CM_RDEPLOY]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x68),   // ... push rbx; sub rsp, 0x68
        [CM_GMENU]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // ... sub rsp, 0x1000 (then a page touch and the rest)
     },
     .data = {
        [CMD_USER_SITE]   = {0xbd8465a,  0x6, 0xad80cdd686123a06},   // call [rip+x] -> CM_ROWS, in CM_USER
        [CMD_DM_SITE]     = {0xbd80d10,  0x6, 0x15649f41cd1214b3},   // call [rip+x] -> CM_ROWS, in the DM row builder
        [CMD_SERVER_SITE] = {0x102b5d75, 0x5, 0x5e6c6265476eb202},   // call CM_SROWS, in the server builder
        [CMD_SUBMENU_FLAG] = {0x13ee6145, 0x7, 0xcaacd8db8fdc9124},  // mov byte [rbx+0x49f], 1: in its constructor
        [CMD_RPROFILE_SITE] = {0xbb995f9, 0x6, 0x1fae6db392d8463d},  // call [rip+x] -> CM_RDEPLOY, in CM_RPROFILE
     }},
    {"2.0.102170",
     .fn = {
        [CM_USER]      = {0xbd847f7,  0x40,  0xf3e616d500f76478},
        [CM_ROWS]      = {0x13f6993c, 0x40,  0x96e947f1e7b0e7c9},
        [CM_PROPS]     = {0x1403dee6, 0x40,  0xa56e3d62f3087d4c},
        [CM_WITH_ID]   = {0x11ac6eb6, 0x40,  0xd366bd0b65860ad5},
        [CM_WITH_ICON] = {0x11d9f961, 0x40,  0xad8c7765ed9604b3},
        [CM_GROW]      = {0x11da62e0, 0x40,  0xc8d504238cdc901e},
        [CM_CORE]      = {0xe73232d,  0x8f,  0x71e85902c8b26d8d},   // whole
        [CM_SUBNEW]    = {0xe730a40,  0x91,  0x9a97214252ca7ff7},   // whole
        [CM_SROWS]     = {0x102b3b97, 0x40,  0xed54702a4ed81817},
        [CM_SNEW]      = {0x1434e6af, 0x19c, 0x78056e615895d7a2},   // whole
        [CM_SGROW]     = {0x1070be80, 0x40,  0xe4e5b38a8c9d67d0},
        [CM_SELECT]    = {0xdb4c245,  0x45,  0x07ec440adf5aaab7},   // whole
        [CM_SBUILD]    = {0x102b4c02, 0x40,  0x47093a6c3cb91957},
        [CM_SSUB]      = {0x102b6593, 0x40,  0xe325047e7f8140e4},
        [CM_RMENU]     = {0xfe37283,  0x40,  0xd3768daf9a8d557b},
        [CM_RPROFILE]  = {0xbb99813,  0x40,  0x0671cb794d9f4ce0},
        [CM_RDEPLOY]   = {0xbafe802,  0x40,  0x72370315116cf090},
        [CM_GMENU]     = {0xce00fc6,  0x40,  0xe2d0adb924529cda},
        [CM_VIEWER]    = {0xf8a63d8,  0x55d, 0x3db30fbe4ad2c85b},
        [CM_VIEWER_MAP] = {0xf8b85f7,  0x92,  0x776aee6af843ac45},
     },
     .start = {
        [CM_USER]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xd8, 0x02, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x2d8
        [CM_ROWS]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x88, 0x04, 0x00, 0x00),   // ... sub rsp, 0x488
        [CM_SROWS]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x48, 0x0e, 0x00, 0x00),   // ... sub rsp, 0xe48
        [CM_SELECT] = START(0x53, 0x48, 0x83, 0xec, 0x20, 0x48, 0x89, 0xfb, 0x48, 0x8b, 0x06, 0x48, 0x89, 0xe7),   // push rbx; sub rsp, 0x20; mov rbx, rdi; mov rax, qword ptr [rsi]; mov rdi, rsp
        [CM_SBUILD] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // ... sub rsp, 0x1000
        [CM_SSUB]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x78, 0x0e, 0x00, 0x00),   // ... sub rsp, 0xe78
        [CM_RMENU]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xf8, 0x02, 0x00, 0x00),   // ... sub rsp, 0x2f8
        [CM_RPROFILE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x78, 0x02, 0x00, 0x00),   // ... sub rsp, 0x278
        [CM_RDEPLOY]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x68),   // ... push rbx; sub rsp, 0x68
        [CM_GMENU]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // ... sub rsp, 0x1000 (then a page touch and the rest)
     },
     .data = {
        [CMD_USER_SITE]   = {0xbd8499a,  0x6, 0x8aab41be9f30b144},   // call [rip+x] -> CM_ROWS, in CM_USER
        [CMD_DM_SITE]     = {0xbd81050,  0x6, 0xa8f3cf289b76f614},   // call [rip+x] -> CM_ROWS, in the DM row builder
        [CMD_SERVER_SITE] = {0x102b60b5, 0x5, 0x5e6c6265476eb202},   // call CM_SROWS, in the server builder
        [CMD_SUBMENU_FLAG] = {0x13ee6485, 0x7, 0xcaacd8db8fdc9124},  // mov byte [rbx+0x49f], 1: in its constructor
        [CMD_RPROFILE_SITE] = {0xbb99939, 0x6, 0x313f7da56bcd1493},  // call [rip+x] -> CM_RDEPLOY, in CM_RPROFILE
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [CM_USER]      = {0x1264bc0,  0x40,  0xeb79d56341be48a8},
        [CM_ROWS]      = {0xa0587cd,  0x40,  0x3ee3bc368937559b},
        [CM_PROPS]     = {0xa0c6b23,  0x40,  0xcb070d5ef96b60a2},
        [CM_WITH_ID]   = {0x8b5f315,  0x40,  0x135022859cb1a3dd},
        [CM_WITH_ICON] = {0x8d054f2,  0x40,  0x59706a9f3fbd602c},
        [CM_GROW]      = {0x8a33990,  0x40,  0xb811647c8f8eb552},
        [CM_CORE]      = {0x633fe06,  0x80,  0xadb1e93dde41044e},   // whole
        [CM_SUBNEW]    = {0x29c3e47,  0x8a,  0xce7363954e857bce},   // whole
        [CM_SROWS]     = {0x122eda09, 0x40,  0xdcae68bc7122393b},
        [CM_SNEW]      = {0xda88359,  0x17d, 0xdaec502eafe8e76c},   // whole
        [CM_SGROW]     = {0x6fc4450,  0x40,  0xa82ce3560b210b5c},
        [CM_SELECT]    = {0x3c5f8b0,  0x47,  0xb2410cdd53ef20a8},   // whole
        [CM_SBUILD]    = {0x122eef57, 0x40,  0xc759a32c47d57ec5},
        [CM_SSUB]      = {0x122f11e4, 0x40,  0x1129fe663dfbc028},
        [CM_RMENU]     = {0x69b8818,  0x40,  0x255055bb4720fa75},
        [CM_RPROFILE]  = {0x13b1ee0,  0x40,  0xcd0ac31f53d0588c},
        [CM_RDEPLOY]   = {0x136f4f6,  0x40,  0x26d204f86e08e042},
        [CM_GMENU]     = {0x2b8c900,  0x40,  0x704fcdc49c249592},
        [CM_VIEWER]    = {0x54f033c,  0x5ac, 0xf2eb70cfb70f5682},
        [CM_VIEWER_MAP] = {0x549b0f6,  0x86,  0x1ead553afce58796},
     },
     .start = {
        [CM_USER]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x03, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; sub rsp, 0x308
        [CM_ROWS]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x04, 0x00, 0x00),   // ... sub rsp, 0x4c8
        [CM_SROWS]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x88, 0x0e, 0x00, 0x00),   // ... sub rsp, 0xe88
        [CM_SELECT] = START(0x56, 0x48, 0x83, 0xec, 0x40, 0x48, 0x89, 0xce, 0x48, 0x8b, 0x02, 0x48, 0x8d, 0x4c, 0x24, 0x20),   // push rsi; sub rsp, 0x40; mov rsi, rcx; mov rax, qword ptr [rdx]; lea rcx, [rsp + 0x20]
        [CM_SBUILD] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0x98, 0x13, 0x00, 0x00),   // ... push rbx; mov eax, 0x1398 (then __chkstk)
        [CM_SSUB]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x0e, 0x00, 0x00),   // ... sub rsp, 0xeb8
        [CM_RMENU]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x58, 0x03, 0x00, 0x00),   // ... push rbx; sub rsp, 0x358
        [CM_RPROFILE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xd0, 0x02, 0x00, 0x00),   // push rbp; push r15; push r14; push r12; push rsi; push rdi; push rbx; sub rsp, 0x2d0
        [CM_RDEPLOY]  = START(0x55, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xd0, 0x00, 0x00, 0x00, 0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push rbp; push r14; push rsi; push rdi; push rbx; sub rsp, 0xd0; lea rbp, [rsp + 0x80]
        [CM_GMENU]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0x98, 0x11, 0x00, 0x00),   // ... push rbx; mov eax, 0x1198 (then __chkstk)
     },
     .data = {
        [CMD_USER_SITE]    = {0x1264d9c,  0x5, 0xae6378e89e7469b6},   // call CM_ROWS, in CM_USER
        [CMD_DM_SITE]      = {0x125fb01,  0x5, 0xe6dae79457dd037b},   // call CM_ROWS, in the DM row builder
        [CMD_SERVER_SITE]  = {0x122f0777, 0x5, 0xb8b9ad00fdbc440a},   // call CM_SROWS, the server builder's end
        [CMD_SUBMENU_FLAG] = {0xa01c7d9,  0x7, 0xcaacd8db8fdc9124},  // mov byte [rbx+0x49f], 1: in its constructor
        [CMD_SERVER_SITE2] = {0x122ef3d6, 0x5, 0x7396c7d641cb24f5},   // the same, its other copy of that end
        [CMD_RPROFILE_SITE] = {0x13b2031, 0x5, 0x5ed836cf52d75085},  // call CM_RDEPLOY, in CM_RPROFILE
     }},
    {"2.0.102170",
     .fn = {
        [CM_USER]      = {0x1264bc0,  0x40,  0xeb79d56341be48a8},
        [CM_ROWS]      = {0xa0587cd,  0x40,  0x3ee3bc368937559b},
        [CM_PROPS]     = {0xa0c6b23,  0x40,  0xcb070d5ef96b60a2},
        [CM_WITH_ID]   = {0x8b5f315,  0x40,  0x5653e879488cb3ea},
        [CM_WITH_ICON] = {0x8d054f2,  0x40,  0x59706a9f3fbd602c},
        [CM_GROW]      = {0x8a33990,  0x40,  0xd77e9a5b644fecd9},
        [CM_CORE]      = {0x633fe06,  0x80,  0x8630290942a0d30b},   // whole
        [CM_SUBNEW]    = {0x29c3e47,  0x8a,  0x76c6cc7aad076cc9},   // whole
        [CM_SROWS]     = {0x122f32b9, 0x40,  0xdcae68bc7122393b},
        [CM_SNEW]      = {0xda92c39,  0x17d, 0x5a445cddd506584d},   // whole
        [CM_SGROW]     = {0x6fc4450,  0x40,  0x91d2b0fe7faf80c4},
        [CM_SELECT]    = {0x3c5f8b0,  0x47,  0xc87a6189fb774f28},   // whole
        [CM_SBUILD]    = {0x122f4807, 0x40,  0xedad61b3eeb80bf5},
        [CM_SSUB]      = {0x122f6a94, 0x40,  0x1129fe663dfbc028},
        [CM_RMENU]     = {0x69b8818,  0x40,  0x255055bb4720fa75},
        [CM_RPROFILE]  = {0x13b1ee0,  0x40,  0xcd0ac31f53d0588c},
        [CM_RDEPLOY]   = {0x136f4f6,  0x40,  0x26d204f86e08e042},
        [CM_GMENU]     = {0x2b8c900,  0x40,  0xdc77a57777b5aa6d},
        [CM_VIEWER]    = {0x54f033c,  0x5ac, 0x4369d49fda9efa25},
        [CM_VIEWER_MAP] = {0x549b0f6,  0x86,  0x0beb4c2dfbae3b9c},
     },
     .start = {
        [CM_USER]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x03, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; sub rsp, 0x308
        [CM_ROWS]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x04, 0x00, 0x00),   // ... sub rsp, 0x4c8
        [CM_SROWS]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x88, 0x0e, 0x00, 0x00),   // ... sub rsp, 0xe88
        [CM_SELECT] = START(0x56, 0x48, 0x83, 0xec, 0x40, 0x48, 0x89, 0xce, 0x48, 0x8b, 0x02, 0x48, 0x8d, 0x4c, 0x24, 0x20),   // push rsi; sub rsp, 0x40; mov rsi, rcx; mov rax, qword ptr [rdx]; lea rcx, [rsp + 0x20]
        [CM_SBUILD] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0x98, 0x13, 0x00, 0x00),   // ... push rbx; mov eax, 0x1398 (then __chkstk)
        [CM_SSUB]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x0e, 0x00, 0x00),   // ... sub rsp, 0xeb8
        [CM_RMENU]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x58, 0x03, 0x00, 0x00),   // ... push rbx; sub rsp, 0x358
        [CM_RPROFILE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xd0, 0x02, 0x00, 0x00),   // push rbp; push r15; push r14; push r12; push rsi; push rdi; push rbx; sub rsp, 0x2d0
        [CM_RDEPLOY]  = START(0x55, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xd0, 0x00, 0x00, 0x00, 0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push rbp; push r14; push rsi; push rdi; push rbx; sub rsp, 0xd0; lea rbp, [rsp + 0x80]
        [CM_GMENU]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0x98, 0x11, 0x00, 0x00),   // ... push rbx; mov eax, 0x1198 (then __chkstk)
     },
     .data = {
        [CMD_USER_SITE]    = {0x1264d9c,  0x5, 0xae6378e89e7469b6},   // call CM_ROWS, in CM_USER
        [CMD_DM_SITE]      = {0x125fb01,  0x5, 0xe6dae79457dd037b},   // call CM_ROWS, in the DM row builder
        [CMD_SERVER_SITE]  = {0x122f6027, 0x5, 0xb8b9ad00fdbc440a},   // call CM_SROWS, the server builder's end
        [CMD_SUBMENU_FLAG] = {0xa01c7d9,  0x7, 0xcaacd8db8fdc9124},  // mov byte [rbx+0x49f], 1: in its constructor
        [CMD_SERVER_SITE2] = {0x122f4c86, 0x5, 0x7396c7d641cb24f5},   // the same, its other copy of that end
        [CMD_RPROFILE_SITE] = {0x13b2031, 0x5, 0x5ed836cf52d75085},  // call CM_RDEPLOY, in CM_RPROFILE
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [CM_USER]      = {0x100f26454, 0x40,  0x140921f2ca0c8f42},
        [CM_ROWS]      = {0x100f23dbc, 0x40,  0x96e5b9d4fdba0edd},
        [CM_PROPS]     = {0x10921bcb4, 0x40,  0xab557b54df9b3244},
        [CM_WITH_ID]   = {0x107097a74, 0x40,  0x63f1aa9e832e0782},
        [CM_WITH_ICON] = {0x1071ff8b4, 0x40,  0x93de941a96164d92},
        [CM_GROW]      = {0x107202248, 0x30,  0xae255ae524e0fdb1},
        [CM_CORE]      = {0x103859110, 0x90,  0x489834279dcb6db7},   // whole
        [CM_SUBNEW]    = {0x103857744, 0x98,  0x0c12b3c1217fecd2},   // whole
        [CM_SROWS]     = {0x105704b9c, 0x40,  0x50c93990e61ebc46},
        [CM_SNEW]      = {0x10945c2cc, 0x150, 0x90ff36ba5c5d9bba},   // whole
        [CM_SGROW]     = {0x105940b68, 0x30,  0x39ce1563e6dc78d3},   // whole
        [CM_SELECT]    = {0x102cb65fc, 0x50,  0x96759b7e82310ea1},   // whole
        [CM_SBUILD]    = {0x105705bdc, 0x40,  0xdacd060992425ba5},
        [CM_SSUB]      = {0x105707104, 0x40,  0x25cfc41eb774c991},
        [CM_RMENU]     = {0x1051d1ecc, 0x40,  0x0742629a2c8dae5e},
        [CM_RPROFILE]  = {0x100e572c0, 0x40,  0xc1b6e7b58f7ac9b6},
        [CM_RDEPLOY]   = {0x100e24670, 0x40,  0xea18353cc74faa74},
        [CM_GMENU]     = {0x101f65aec, 0x40,  0x8d83b980e20e1b1c},
        [CM_VIEWER]    = {0x1049da968, 0x49c, 0xc664281bc69bc86d},
        [CM_VIEWER_MAP] = {0x104a358ac, 0x84,  0x50d61d4292dd51ce},
     },
     .start = {
        [CM_USER]   = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
        [CM_ROWS]   = START(A64(0xd10203ff), A64(0xa9064ff4), A64(0xa9077bfd), A64(0x9101c3fd)),   // sub sp, sp, #0x80; stp x20, x19 / x29, x30; add x29, sp, #0x70
        [CM_SROWS]  = START(A64(0xa9bc5ff8), A64(0xa90157f6), A64(0xa9024ff4), A64(0xa9037bfd)),   // stp x24, x23, [sp, #-0x40]!; stp x22, x21 / x20, x19 / x29, x30
        [CM_SELECT] = START(A64(0xd10103ff), A64(0xa9024ff4), A64(0xa9037bfd), A64(0x9100c3fd)),   // sub sp, sp, #0x40; stp x20, x19 / x29, x30; add x29, sp, #0x30
        [CM_SBUILD] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
        [CM_SSUB]   = START(A64(0xa9bb6ffc), A64(0xa9015ff8), A64(0xa90257f6), A64(0xa9034ff4)),   // stp x28, x27, [sp, #-0x50]!; stp x24, x23 / x22, x21 / x20, x19
        [CM_RMENU]    = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
        [CM_RPROFILE] = START(A64(0x6dbb23e9), A64(0xa9015ff8), A64(0xa90257f6), A64(0xa9034ff4)),   // stp d9, d8, [sp, #-0x50]!; stp x24, x23 / x22, x21 / x20, x19
        [CM_RDEPLOY]  = START(A64(0xd102c3ff), A64(0x6d0623e9), A64(0xa9075ff8), A64(0xa90857f6)),   // sub sp, sp, #0xb0; stp d9, d8, [sp, #0x60]; stp x24, x23 / x22, x21
        [CM_GMENU]    = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
     },
     .data = {
        [CMD_USER_SITE]    = {0x100f26574, 0x4, 0x055d6a15f1b2c5bf},   // bl CM_ROWS, after the person builder
        [CMD_DM_SITE]      = {0x100f27e6c, 0x4, 0x018e7f23dfaf76e2},   // bl CM_ROWS, the inlined DM rows
        [CMD_SERVER_SITE]  = {0x105706cec, 0x4, 0xf14c93be8a92ce92},   // bl CM_SROWS, the server builder's end
        [CMD_SUBMENU_FLAG] = {0x109189e04, 0x8, 0xcaa121e24f8fec18},   // mov w8, #1; strb w8, [x19, #0x49f]
        [CMD_RPROFILE_SITE] = {0x100e573d0, 0x4, 0xafb3bee2dbc5c25f},  // bl CM_RDEPLOY, in CM_RPROFILE
     }},
    {"2.0.102170",
     .fn = {
        [CM_USER]      = {0x100f26454, 0x40,  0x140921f2ca0c8f42},
        [CM_ROWS]      = {0x100f23dbc, 0x40,  0x328a98e94cf0a6e6},
        [CM_PROPS]     = {0x10921bcb4, 0x40,  0xab557b54df9b3244},
        [CM_WITH_ID]   = {0x107097a74, 0x40,  0x229d5758919f7091},
        [CM_WITH_ICON] = {0x1071ff8b4, 0x40,  0x93de941a96164d92},
        [CM_GROW]      = {0x107202248, 0x30,  0xdbcc824015d13bc2},
        [CM_CORE]      = {0x103859110, 0x90,  0x763cead97a0a3fc0},   // whole
        [CM_SUBNEW]    = {0x103857744, 0x98,  0x90488a26d3f65309},   // whole
        [CM_SROWS]     = {0x105704b9c, 0x40,  0x50c93990e61ebc46},
        [CM_SNEW]      = {0x10945c2cc, 0x150, 0xea785018eb2ad826},   // whole
        [CM_SGROW]     = {0x105940b68, 0x30,  0x1b780c0a6a31365c},   // whole
        [CM_SELECT]    = {0x102cb65fc, 0x50,  0x96759b7e82310ea1},   // whole
        [CM_SBUILD]    = {0x105705bdc, 0x40,  0xdacd060992425ba5},
        [CM_SSUB]      = {0x105707104, 0x40,  0x25cfc41eb774c991},
        [CM_RMENU]     = {0x1051d1ecc, 0x40,  0x0742629a2c8dae5e},
        [CM_RPROFILE]  = {0x100e572c0, 0x40,  0xc1b6e7b58f7ac9b6},
        [CM_RDEPLOY]   = {0x100e24670, 0x40,  0xea18353cc74faa74},
        [CM_GMENU]     = {0x101f65aec, 0x40,  0x8d83b980e20e1b1c},
        [CM_VIEWER]    = {0x1049da968, 0x49c, 0x11b3f4d3d933c553},
        [CM_VIEWER_MAP] = {0x104a358ac, 0x84,  0x3ba06f5c567a7f9b},
     },
     .start = {
        [CM_USER]   = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
        [CM_ROWS]   = START(A64(0xd10203ff), A64(0xa9064ff4), A64(0xa9077bfd), A64(0x9101c3fd)),   // sub sp, sp, #0x80; stp x20, x19 / x29, x30; add x29, sp, #0x70
        [CM_SROWS]  = START(A64(0xa9bc5ff8), A64(0xa90157f6), A64(0xa9024ff4), A64(0xa9037bfd)),   // stp x24, x23, [sp, #-0x40]!; stp x22, x21 / x20, x19 / x29, x30
        [CM_SELECT] = START(A64(0xd10103ff), A64(0xa9024ff4), A64(0xa9037bfd), A64(0x9100c3fd)),   // sub sp, sp, #0x40; stp x20, x19 / x29, x30; add x29, sp, #0x30
        [CM_SBUILD] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
        [CM_SSUB]   = START(A64(0xa9bb6ffc), A64(0xa9015ff8), A64(0xa90257f6), A64(0xa9034ff4)),   // stp x28, x27, [sp, #-0x50]!; stp x24, x23 / x22, x21 / x20, x19
        [CM_RMENU]    = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
        [CM_RPROFILE] = START(A64(0x6dbb23e9), A64(0xa9015ff8), A64(0xa90257f6), A64(0xa9034ff4)),   // stp d9, d8, [sp, #-0x50]!; stp x24, x23 / x22, x21 / x20, x19
        [CM_RDEPLOY]  = START(A64(0xd102c3ff), A64(0x6d0623e9), A64(0xa9075ff8), A64(0xa90857f6)),   // sub sp, sp, #0xb0; stp d9, d8, [sp, #0x60]; stp x24, x23 / x22, x21
        [CM_GMENU]    = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
     },
     .data = {
        [CMD_USER_SITE]    = {0x100f26574, 0x4, 0x055d6a15f1b2c5bf},   // bl CM_ROWS, after the person builder
        [CMD_DM_SITE]      = {0x100f27e6c, 0x4, 0x018e7f23dfaf76e2},   // bl CM_ROWS, the inlined DM rows
        [CMD_SERVER_SITE]  = {0x105706cec, 0x4, 0xf14c93be8a92ce92},   // bl CM_SROWS, the server builder's end
        [CMD_SUBMENU_FLAG] = {0x109189e04, 0x8, 0xcaa121e24f8fec18},   // mov w8, #1; strb w8, [x19, #0x49f]
        [CMD_RPROFILE_SITE] = {0x100e573d0, 0x4, 0xafb3bee2dbc5c25f},  // bl CM_RDEPLOY, in CM_RPROFILE
     }},
#endif
    {0},
};
