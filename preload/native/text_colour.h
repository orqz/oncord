// SPDX-License-Identifier: GPL-3.0-or-later
// The colour of a Mana Text (what TEXT_NEW makes). Its render (Linux 0x1576d440, Windows around
// 0xb5140f2, macOS around 0x10a288694) puts the u32 kind and u32 value at +0x2d8 over the style's:
// 0 (TEXT_NEW's) to 8 are the theme's, 9 keeps the style's, 10 takes the value, 0xRRGGBBAA.
#ifndef ONCORD_TEXT_COLOUR_H
#define ONCORD_TEXT_COLOUR_H

#define TEXT_OWN_COLOUR 0x2d8

static void text_colour(uint8_t *text, uint32_t rgba) {
    uint32_t colour[2] = {10, rgba};
    memcpy(text + TEXT_OWN_COLOUR, colour, sizeof colour);
}

#endif
