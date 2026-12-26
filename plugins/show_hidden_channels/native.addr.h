// SPDX-License-Identifier: GPL-3.0-or-later
// ShowHiddenChannels: where Phoenix builds a server's channel list.

// SHC_LIST(out, store, server, opt, channel) -> Vec of rows: the server's channels in order,
// without those you can't see. The list builder (SHC_BUILDER) calls it, which the sidebar
// (SHC_SIDEBAR) and "jump to the next channel" (channel_jump.rs) share. It is three calls:
//   SHC_VIEWER(ctx, store, server)       who is looking: your id, roles, base permissions
//   SHC_VISIBLE(refs, ctx, opt, channel) the channels that viewer sees (SHC_FILTER, SHC_ALLOWED:
//   the check itself)
//   SHC_ROWS(out, refs)                  the rows made of them

// SHC_ALLOWED returns at once for a viewer with every permission, before it looks at a channel's
// flags or overwrites. It and SHC_FILTER are only checked, since the plugin relies on that. On
// Windows SHC_LIST has the first two inlined; the plugin calls the separate copies. On macOS the
// first is inlined and has no copy: the plugin hooks SHC_VISIBLE to change the viewer SHC_LIST made,
// and SHC_VIEWER is what SHC_LIST calls to work out the base permissions (only checked).

// SHC_CAN_SEE   (store, channel id): Phoenix's own "may I see this channel"
// SHC_CHANNEL   (&store.channels, &id): the channel, or NULL
// SHC_MODEL     (out, store, x, server, row, y, z): what a row shows. Its name is "No Access" (in
//               your language) for a channel with the OBFUSCATED flag (byte +0x8a, bit 1).
// SHC_NAVIGATE  VDC_NAVIGATE (vc_double_click/native.addr.h)

// To find them: SHC_CAN_SEE is the short function that takes bit 10 of the permission function's
// answer. The builder calls it, SHC_CHANNEL and SHC_LIST in that order. The rest follow from
// SHC_LIST's calls; SHC_ALLOWED is the only small function with both 0x3f7fffffffffff and the bit
// set 0xc1c0a. SHC_MODEL calls the function that reads "NO_ACCESS", and stores 2 when there's no
// channel. The offsets are the same on every OS.
// On macOS: SHC_CAN_SEE is the only function under 40 bytes with ubfx x0, x0, #10, #1, and
// SHC_BUILDER the only caller of it between 4 and 9 KB.

enum {
    SHC_LIST,
    SHC_VIEWER,
    SHC_VISIBLE,
    SHC_ROWS,
    SHC_CAN_SEE,
    SHC_CHANNEL,
    SHC_SIDEBAR,
    SHC_MODEL,
    SHC_NAVIGATE,
    SHC_FILTER,
    SHC_ALLOWED,
    SHC_BUILDER,
    SHC_NFN
};
enum { SHC_NDATA };

#define SHC_CHANNELS 0x3af0      // store: its channels, by id

#define SHC_CTX_SIZE 0x70        // the viewer:
#define SHC_CTX_YOU 0x00         // 1 = signed in
#define SHC_CTX_HAS_OWNER 0x10   // 1 = the server has an owner, 2 = no such server
#define SHC_CTX_OWNER 0x18
#define SHC_CTX_USER 0x40
#define SHC_CTX_BASE 0x50        // permissions before any channel's overwrites
#define SHC_EVERYTHING 0x3f7fffffffffffull

#define SHC_ROW_SIZE 0x20        // a row:
#define SHC_ROW_ID 0x10
#define SHC_ROW_CATEGORY 0x1a

#define SHC_CH_NAME 0x60         // a channel: its name, Arc<str>
#define SHC_CH_OVERWRITES 0x78   // Arc of a Vec: entries at +0x18, their number at +0x20
#define SHC_CH_FLAGS 0x88
#define SHC_CH_TYPE 0xbc
#define SHC_OW_SIZE 0x20         // an overwrite: id, allow, deny, then 0 = role, 1 = person
#define SHC_OBFUSCATED (1u << 17)

#define SHC_MODEL_NAME 0x80      // a row's model: the name, Arc<str>
#define SHC_MODEL_ID 0x90
#define SHC_MODEL_NONE 2         // its first word when there is none

static const struct native_build SHC_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        // each the whole function
        [SHC_LIST]     = {0x1a05c6d0, 0x90, 0x103dd03497dbda75},
        [SHC_VIEWER]   = {0x1a05c530, 0x1a0, 0xe528a8993828abd6},
        [SHC_VISIBLE]  = {0x19fffaf0, 0xc0, 0xa7fc6ec47a1f1267},
        [SHC_ROWS]     = {0x1a258d50, 0xd0, 0xf8273a43340b741d},
        [SHC_CAN_SEE]  = {0x1a05ea40, 0x10, 0x55daed8278a90a95},
        [SHC_CHANNEL]  = {0x19fb2ca0, 0x30, 0x69f9d6a1090264a9},
        [SHC_SIDEBAR]  = {0x183135a3, 0xac7, 0xf45f7f512ea00a8f},
        [SHC_MODEL]    = {0x1831c85c, 0xd4e, 0x1ff2bb5061b36f7a},
        [SHC_NAVIGATE] = {0x11d72413, 0x3bb, 0x29497268ddbf3862},
        [SHC_FILTER]   = {0x19fffe20, 0x5c0, 0xb5237088b6f3f62f},
        [SHC_ALLOWED]  = {0x19ebeda0, 0x320, 0xb447740c22f46b3d},
        [SHC_BUILDER]  = {0x1831406a, 0x16e0, 0x413aa3a7f059cb2f},
     },
     .start = {
        [SHC_LIST]     = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x98, 0x00, 0x00, 0x00),   // push r15; push r14; push r12; push rbx; sub rsp, 0x98
        [SHC_SIDEBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x08, 0x02, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x208
        [SHC_MODEL]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xe8, 0x01, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x1e8
        [SHC_NAVIGATE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x01, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x1b8
     }},
    {"2.0.102170",
     .fn = {
        // each the whole function
        [SHC_LIST]     = {0x1a05cbd0, 0x90, 0x218a246dea6b9565},
        [SHC_VIEWER]   = {0x1a05ca30, 0x1a0, 0xe528a8993828abd6},
        [SHC_VISIBLE]  = {0x19fffff0, 0xc0, 0x05fd2861ee395a87},
        [SHC_ROWS]     = {0x1a259250, 0xd0, 0xacdc235a22f0a9c5},
        [SHC_CAN_SEE]  = {0x1a05ef40, 0x10, 0x55daed8278a90a95},
        [SHC_CHANNEL]  = {0x19fb31a0, 0x30, 0xccf27d76aeab5841},
        [SHC_SIDEBAR]  = {0x18313ac3, 0xac7, 0x9fd6a2996185b52a},
        [SHC_MODEL]    = {0x1831cd7c, 0xd4e, 0xb704d9d51832b5dc},
        [SHC_NAVIGATE] = {0x11d72753, 0x3bb, 0x49dbb45a1fc8b278},
        [SHC_FILTER]   = {0x1a000320, 0x5c0, 0x53beba059d1b1b97},
        [SHC_ALLOWED]  = {0x19ebf2a0, 0x320, 0x3f7c4fae7574a27d},
        [SHC_BUILDER]  = {0x1831458a, 0x16e0, 0x368b3cac4d481abe},
     },
     .start = {
        [SHC_LIST]     = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x98, 0x00, 0x00, 0x00),   // push r15; push r14; push r12; push rbx; sub rsp, 0x98
        [SHC_SIDEBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x08, 0x02, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x208
        [SHC_MODEL]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xe8, 0x01, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x1e8
        [SHC_NAVIGATE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x01, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x1b8
     }},
    {"2.0.102204",
     .fn = {
        // each the whole function
        [SHC_LIST]     = {0x1a0659a0, 0x90, 0x3f3a14a953d8ca9b},
        [SHC_VIEWER]   = {0x1a065800, 0x1a0, 0xe628bd0a9f730f54},
        [SHC_VISIBLE]  = {0x1a008dc0, 0xc0, 0xe48ef7039890456c},
        [SHC_ROWS]     = {0x1a262020, 0xd0, 0x9b5232461752342d},
        [SHC_CAN_SEE]  = {0x1a067d10, 0x10, 0x6721257bba13d320},
        [SHC_CHANNEL]  = {0x19fbbf70, 0x30, 0xa5573d83b8581e33},
        [SHC_SIDEBAR]  = {0x1831d103, 0xac7, 0xdddc8c5f7b15e0cc},
        [SHC_MODEL]    = {0x183263bc, 0xd4e, 0xf2b7823207ab550a},
        [SHC_NAVIGATE] = {0x11d78a93, 0x3bb, 0x09e0b54aeb730c4c},
        [SHC_FILTER]   = {0x1a0090f0, 0x5c0, 0xac0b3f671b4995c0},
        [SHC_ALLOWED]  = {0x19ec8070, 0x320, 0xb78681cff0b66d57},
        [SHC_BUILDER]  = {0x1831dbca, 0x16e0, 0x864ff5168b7c2fea},
     },
     .start = {
        [SHC_LIST]     = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x98, 0x00, 0x00, 0x00),   // push r15; push r14; push r12; push rbx; sub rsp, 0x98
        [SHC_SIDEBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x08, 0x02, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x208
        [SHC_MODEL]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xe8, 0x01, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x1e8
        [SHC_NAVIGATE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xb8, 0x01, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x1b8
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        // each the whole function
        [SHC_LIST]     = {0xccf8bd0, 0x26b, 0x57fc41ac03277141},
        [SHC_VIEWER]   = {0xccf8a50, 0x17a, 0x01f2c767b4059d62},
        [SHC_VISIBLE]  = {0xbe57560, 0xb3, 0x123ee3c11445e2ab},
        [SHC_ROWS]     = {0xbf797b0, 0x9e, 0xd901d1ea99ed72d6},
        [SHC_CAN_SEE]  = {0xccfba40, 0x14, 0xeb89f979e2a1e428},
        [SHC_CHANNEL]  = {0xcc552e0, 0x33, 0x2c7f6add957db956},
        [SHC_SIDEBAR]  = {0xe459da3, 0x9c7, 0xe9d72e4cd3562716},
        [SHC_MODEL]    = {0xe4648cf, 0xcbf, 0x0f2b93ad7f69a7fa},
        [SHC_NAVIGATE] = {0x89ff5c9, 0x3a0, 0xfb1960eaabe33d02},
        [SHC_FILTER]   = {0xbe578d0, 0x4ae, 0xa20168a4f3a9af3d},
        [SHC_ALLOWED]  = {0xbdf6d40, 0x32b, 0x7940d4236f62299b},
        [SHC_BUILDER]  = {0xe45a980, 0x143d, 0xff62e05437df43f6},
     },
     .start = {
        // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; sub rsp, 0x138 (0x258, 0x208, 0x1e8)
        [SHC_LIST]     = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x38, 0x01, 0x00, 0x00),
        [SHC_SIDEBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x58, 0x02, 0x00, 0x00),
        [SHC_MODEL]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x02, 0x00, 0x00),
        [SHC_NAVIGATE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xe8, 0x01, 0x00, 0x00),
     }},
    {"2.0.102170",
     .fn = {
        // each the whole function
        [SHC_LIST]     = {0xccfa940, 0x26b, 0x1d7335522c516aec},
        [SHC_VIEWER]   = {0xccfa7c0, 0x17a, 0xf339e6d5ac8426cf},
        [SHC_VISIBLE]  = {0xbe57560, 0xb3, 0xbfa3989e4dd3d878},
        [SHC_ROWS]     = {0xbf797b0, 0x9e, 0x9f82190e044e4591},
        [SHC_CAN_SEE]  = {0xccfd7b0, 0x14, 0xeb89f979e2a1e428},
        [SHC_CHANNEL]  = {0xcc57050, 0x33, 0x2c7f6add957db956},
        [SHC_SIDEBAR]  = {0xe47aac3, 0x9c7, 0x78e9abc37cf9d98d},
        [SHC_MODEL]    = {0xe4855ef, 0xcbf, 0xd42041fd1c36a319},
        [SHC_NAVIGATE] = {0x89ff5c9, 0x3a0, 0xfbd7ba046db55731},
        [SHC_FILTER]   = {0xbe578d0, 0x4ae, 0x9050780b62d0a82a},
        [SHC_ALLOWED]  = {0xbdf6d40, 0x32b, 0x8b2f693891af4a1a},
        [SHC_BUILDER]  = {0xe47b6a0, 0x143d, 0xc1d1f71440fff781},
     },
     .start = {
        // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; sub rsp, 0x138 (0x258, 0x208, 0x1e8)
        [SHC_LIST]     = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x38, 0x01, 0x00, 0x00),
        [SHC_SIDEBAR]  = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x58, 0x02, 0x00, 0x00),
        [SHC_MODEL]    = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x08, 0x02, 0x00, 0x00),
        [SHC_NAVIGATE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xe8, 0x01, 0x00, 0x00),
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        // each the whole function
        [SHC_LIST]     = {0x10e1700d8, 0x2e8, 0x9ebb8d4b2ae76027},
        [SHC_VIEWER]   = {0x10e16b494, 0x3e0, 0xd55187de34b07226},
        [SHC_VISIBLE]  = {0x10de55be4, 0x1d0, 0x136c35e24b779451},
        [SHC_ROWS]     = {0x10df34ddc, 0xc4, 0xaa6446a259e05b01},
        [SHC_CAN_SEE]  = {0x10e173b14, 0x18, 0xa40472c9c490a8bc},
        [SHC_CHANNEL]  = {0x10e0e8794, 0x144, 0x4c0eb9e88a69c9e4},
        [SHC_SIDEBAR]  = {0x10c6ffa18, 0x780, 0xe78540fb39536c4b},
        [SHC_MODEL]    = {0x10c7074b0, 0xa5c, 0xc84696d231828feb},
        [SHC_NAVIGATE] = {0x106fb9d48, 0x334, 0x66842dfd937ccf41},
        [SHC_FILTER]   = {0x10de5604c, 0x42c, 0x4ca51bf527337757},
        [SHC_ALLOWED]  = {0x10de0394c, 0x3ac, 0x2456fbd79bb3f84a},
        [SHC_BUILDER]  = {0x10c700198, 0x104c, 0x49d8b93581926cc3},
     },
     .start = {
        // sub sp (or stp d9, d8 with it), then registers saved
        [SHC_LIST]     = START(A64(0xd10583ff), A64(0x6d0f23e9), A64(0xa9106ffc), A64(0xa91167fa)),
        [SHC_VISIBLE]  = START(A64(0xd102c3ff), A64(0x6d0423e9), A64(0xa9056ffc), A64(0xa90667fa)),
        [SHC_SIDEBAR]  = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),
        [SHC_MODEL]    = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),
        [SHC_NAVIGATE] = START(A64(0xa9bb67fa), A64(0xa9015ff8), A64(0xa90257f6), A64(0xa9034ff4)),
     }},
    {"2.0.102170",
     .fn = {
        // each the whole function
        [SHC_LIST]     = {0x10e170b18, 0x2e8, 0xc1cc773d4f3f10ef},
        [SHC_VIEWER]   = {0x10e16bed4, 0x3e0, 0xe0d75f5e3254e6c2},
        [SHC_VISIBLE]  = {0x10de56624, 0x1d0, 0xe675d4b98606fa8f},
        [SHC_ROWS]     = {0x10df3581c, 0xc4, 0xd05c4b01b01fdcd8},
        [SHC_CAN_SEE]  = {0x10e174554, 0x18, 0xa40472c9c490a8bc},
        [SHC_CHANNEL]  = {0x10e0e91d4, 0x144, 0x0f1376040cdfaea6},
        [SHC_SIDEBAR]  = {0x10c700458, 0x780, 0xb53fdae842341057},
        [SHC_MODEL]    = {0x10c707ef0, 0xa5c, 0xeedc360976007b87},
        [SHC_NAVIGATE] = {0x106fb9d48, 0x334, 0xcb9a22a22a983448},
        [SHC_FILTER]   = {0x10de56a8c, 0x42c, 0x420399a179a10e86},
        [SHC_ALLOWED]  = {0x10de0438c, 0x3ac, 0x65d72600302cf01f},
        [SHC_BUILDER]  = {0x10c700bd8, 0x104c, 0xd65c9f3efc18cdbf},
     },
     .start = {
        // sub sp (or stp d9, d8 with it), then registers saved
        [SHC_LIST]     = START(A64(0xd10583ff), A64(0x6d0f23e9), A64(0xa9106ffc), A64(0xa91167fa)),
        [SHC_VISIBLE]  = START(A64(0xd102c3ff), A64(0x6d0423e9), A64(0xa9056ffc), A64(0xa90667fa)),
        [SHC_SIDEBAR]  = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),
        [SHC_MODEL]    = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),
        [SHC_NAVIGATE] = START(A64(0xa9bb67fa), A64(0xa9015ff8), A64(0xa90257f6), A64(0xa9034ff4)),
     }},
#endif
    {0},
};
