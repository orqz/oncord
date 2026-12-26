// SPDX-License-Identifier: GPL-3.0-or-later
// PlainFolderIcon: where a server folder picks its grid of server icons or its folder glyph.

// The folder renderer is the one function that loads "guild-folder-media-badge" twice. By the
// open/close progress (f32) it draws the open folder's glyph (>= 1.0), the 2x2 grid with the media
// badge (<= 0.0), or one sliding into the other. The patch makes the first test always true.

enum { PFI_RENDER, PFI_NFN };
enum { PFI_NDATA };

static const struct native_build PFI_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [PFI_RENDER] = {0xcaa51af, 0x2cb8, 0x83174acf19f7f52c},     // the whole renderer
     },
     .patch = {
        // ucomiss progress, 1.0; jae glyph -> nop; jmp glyph (same rel32)
        {0xcaa592b, FROM(0x0f, 0x83, 0x97, 0x02, 0x00, 0x00), TO(0x90, 0xe9, 0x97, 0x02, 0x00, 0x00)},
     }},
    {"2.0.102170",
     .fn = {
        [PFI_RENDER] = {0xcaa54ef, 0x2cb8, 0x051609f8dfcbbeeb},     // the whole renderer
     },
     .patch = {
        // ucomiss progress, 1.0; jae glyph -> nop; jmp glyph (same rel32)
        {0xcaa5c6b, FROM(0x0f, 0x83, 0x97, 0x02, 0x00, 0x00), TO(0x90, 0xe9, 0x97, 0x02, 0x00, 0x00)},
     }},
    {"2.0.102204",
     .fn = {
        [PFI_RENDER] = {0xcaa74af, 0x2cb8, 0x38e430047d110e92},     // the whole renderer
     },
     .patch = {
        // ucomiss progress, 1.0; jae glyph -> nop; jmp glyph (same rel32)
        {0xcaa7c2b, FROM(0x0f, 0x83, 0x97, 0x02, 0x00, 0x00), TO(0x90, 0xe9, 0x97, 0x02, 0x00, 0x00)},
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [PFI_RENDER] = {0x26b9328, 0x2708, 0x28a2552ae9a068af},     // the whole renderer
     },
     .patch = {
        // ucomiss progress, [1.0]; jae glyph -> nop; jmp glyph (same rel32)
        {0x26b9bbd, FROM(0x0f, 0x83, 0x5c, 0x03, 0x00, 0x00), TO(0x90, 0xe9, 0x5c, 0x03, 0x00, 0x00)},
     }},
    {"2.0.102170",
     .fn = {
        [PFI_RENDER] = {0x26b9328, 0x2708, 0x64fb597f48b2dfca},     // the whole renderer
     },
     .patch = {
        // ucomiss progress, [1.0]; jae glyph -> nop; jmp glyph (same rel32)
        {0x26b9bbd, FROM(0x0f, 0x83, 0x5c, 0x03, 0x00, 0x00), TO(0x90, 0xe9, 0x5c, 0x03, 0x00, 0x00)},
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [PFI_RENDER] = {0x101b8ef88, 0x20d4, 0x31cdc33cfab4355e},   // the whole renderer
     },
     .patch = {
        // fcmp progress, #1.0; b.ge glyph -> b glyph (+0x1b0)
        {0x101b8f548, FROM(A64(0x54000d8a)), TO(A64(0x1400006c))},
     }},
    {"2.0.102170",
     .fn = {
        [PFI_RENDER] = {0x101b8ef88, 0x20d4, 0xf745c216f30349d9},   // the whole renderer
     },
     .patch = {
        // fcmp progress, #1.0; b.ge glyph -> b glyph (+0x1b0)
        {0x101b8f548, FROM(A64(0x54000d8a)), TO(A64(0x1400006c))},
     }},
#endif
    {0},
};
