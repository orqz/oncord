// SPDX-License-Identifier: GPL-3.0-or-later
// ImageLink: where Phoenix decides whether a message's text is left out.

// IL_ONLY_LINK, only_link(parts, how many, embeds, how many, ...) -> bool: true for a text of one
// part, a link, with one embed of the type "image" or "gifv" that will be drawn. It starts by
// comparing the number of embeds with 1 and jumping to its "false" end; the patch always jumps
// there.

enum { IL_ONLY_LINK, IL_NFN };
enum { IL_NDATA };

static const struct native_build IL_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [IL_ONLY_LINK] = {0x19631fa0, 0xa0, 0x6e92c783cc45cb8a},    // the whole function
     },
     .patch = {
        {0x19631fa8, FROM(0x0f, 0x85), TO(0x90, 0xe9)},    // jne false -> nop; jmp false
     }},
    {"2.0.102170",
     .fn = {
        [IL_ONLY_LINK] = {0x196324c0, 0xa0, 0xbf0cf03d51150d91},    // the whole function
     },
     .patch = {
        {0x196324c8, FROM(0x0f, 0x85), TO(0x90, 0xe9)},    // jne false -> nop; jmp false
     }},
    {"2.0.102204",
     .fn = {
        [IL_ONLY_LINK] = {0x1963ba60, 0xa0, 0x0139de9dfdbb33db},    // the whole function
     },
     .patch = {
        {0x1963ba68, FROM(0x0f, 0x85), TO(0x90, 0xe9)},    // jne false -> nop; jmp false
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [IL_ONLY_LINK] = {0xe83e700, 0xa7, 0x6acd8b371118d435},     // the whole function
     },
     .patch = {
        {0xe83e70a, FROM(0x0f, 0x85), TO(0x90, 0xe9)},     // jne false -> nop; jmp false
     }},
    {"2.0.102170",
     .fn = {
        [IL_ONLY_LINK] = {0xe85f350, 0xa7, 0x7e476b327fbfea68},     // the whole function
     },
     .patch = {
        {0xe85f35a, FROM(0x0f, 0x85), TO(0x90, 0xe9)},     // jne false -> nop; jmp false
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [IL_ONLY_LINK] = {0x10d6e203c, 0x108, 0xe39b108c6759ca7b},  // the whole function
     },
     .patch = {
        {0x10d6e204c, FROM(A64(0x54000561)), TO(A64(0x1400002b))},  // b.ne false -> b false
     }},
    {"2.0.102170",
     .fn = {
        [IL_ONLY_LINK] = {0x10d6e2a7c, 0x108, 0xcbfdd6727c5576c4},  // the whole function
     },
     .patch = {
        {0x10d6e2a8c, FROM(A64(0x54000561)), TO(A64(0x1400002b))},  // b.ne false -> b false
     }},
#endif
    {0},
};
