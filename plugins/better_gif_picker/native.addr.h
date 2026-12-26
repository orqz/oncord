// SPDX-License-Identifier: GPL-3.0-or-later
// BetterGifPicker: the message handler of the chat bar's GIF picker, in
// discord-desktop-expressions. To find it: the picker's "SEARCH_KLIPY" text and its back button.

// The view's page is the byte at +0x480: 0xff the front page (every opening starts there), 0
// trending, 1 favourites, others a category or a search.

// BGP_HANDLE  handle(view, &message, cx), hooked. The message's first byte: 0 the search text
//             changed, 1 Back, 2 a front-page tile clicked (its index at +8); 6 and 10 come by
//             themselves. cx: the App at +0, the entity id at +8 (slot and version, never reused).
// BGP_TILE    only checked: view+0x410 leads to the tiles, the list at +0x18, its length at +0x20,
//             0x38 bytes a tile
// BGP_KIND    only checked: a tile's kind, its byte at +0x31: 0 Favorites, 1 Trending, others a
//             category

enum { BGP_HANDLE, BGP_TILE, BGP_KIND, BGP_NFN };
enum { BGP_NDATA };

#define BGP_PAGE 0x480          // the page byte in the view
#define BGP_PAGE_FRONT 0xff
#define BGP_TILES 0x410         // counted pointer to the tiles, or null
#define BGP_TILES_PTR 0x18      // in that: the list
#define BGP_TILES_LEN 0x20      // and its length
#define BGP_TILE_SIZE 0x38
#define BGP_TILE_KIND 0x31
#define BGP_KIND_FAVORITES 0
#define BGP_CX_ID 8             // the entity id in a Context
#define BGP_MSG_SEARCH 0
#define BGP_MSG_BACK 1
#define BGP_MSG_TILE 2
#define BGP_MSG_SIZE 32         // what the handler reads of a message

static const struct native_build BGP_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [BGP_HANDLE] = {0x10fdf754, 0x40, 0x740690b660ba6b38},
        [BGP_TILE] = {0x10fdfe46, 0x22, 0xd72e244b9cb23a44},
        [BGP_KIND] = {0x10fe0691, 0x21, 0xb7ba08e94e154ef8},
     },
     .start = {
        [BGP_HANDLE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x88, 0x0b, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xb88
     }},
    {"2.0.102170",
     .fn = {
        [BGP_HANDLE] = {0x10fdfa94, 0x40, 0xa52d4c62ca6c0aea},
        [BGP_TILE] = {0x10fe0186, 0x22, 0xd72e244b9cb23a44},
        [BGP_KIND] = {0x10fe09d1, 0x21, 0xb7ba08e94e154ef8},
     },
     .start = {
        [BGP_HANDLE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x88, 0x0b, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xb88
     }},
    {"2.0.102204",
     .fn = {
        [BGP_HANDLE] = {0x10fe5dd4, 0x40, 0x5a263799c24d6e1a},
        [BGP_TILE] = {0x10fe64c6, 0x22, 0xd72e244b9cb23a44},
        [BGP_KIND] = {0x10fe6d11, 0x21, 0xb7ba08e94e154ef8},
     },
     .start = {
        [BGP_HANDLE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x88, 0x0b, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0xb88
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [BGP_HANDLE] = {0x12016654, 0x40, 0x4aafcf9c4c495e31},
        [BGP_TILE] = {0x12016de3, 0x22, 0x99ddaebca4a93428},
        [BGP_KIND] = {0x120179fb, 0x1d, 0x6dacad9e991d18c5},
     },
     .start = {
        [BGP_HANDLE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x18, 0x0c, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xc18
     }},
    {"2.0.102170",
     .fn = {
        [BGP_HANDLE] = {0x1201bf04, 0x40, 0x4aafcf9c4c495e31},
        [BGP_TILE] = {0x1201c693, 0x22, 0x99ddaebca4a93428},
        [BGP_KIND] = {0x1201d2ab, 0x1d, 0x6dacad9e991d18c5},
     },
     .start = {
        [BGP_HANDLE] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x18, 0x0c, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0xc18
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [BGP_HANDLE] = {0x106328274, 0x40, 0xc6a5a244d5661c50},
        [BGP_TILE] = {0x106328850, 0x1c, 0x367af16b58a20c76},
        [BGP_KIND] = {0x106329090, 0x18, 0xa96d5622cbd8e937},
     },
     .start = {
        [BGP_HANDLE] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
     }},
    {"2.0.102170",
     .fn = {
        [BGP_HANDLE] = {0x106328274, 0x40, 0xc6a5a244d5661c50},
        [BGP_TILE] = {0x106328850, 0x1c, 0x367af16b58a20c76},
        [BGP_KIND] = {0x106329090, 0x18, 0xa96d5622cbd8e937},
     },
     .start = {
        [BGP_HANDLE] = START(A64(0xa9ba6ffc), A64(0xa90167fa), A64(0xa9025ff8), A64(0xa90357f6)),   // stp x28, x27, [sp, #-0x60]!; stp x26, x25 / x24, x23 / x22, x21
     }},
#endif
    {0},
};
