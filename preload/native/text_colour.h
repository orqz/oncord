// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef ONCORD_TEXT_COLOUR_H
#define ONCORD_TEXT_COLOUR_H

#define TEXT_OWN_COLOUR 0x2d8

static void text_colour(uint8_t *text, uint32_t rgba) {
    uint32_t colour[2] = {10, rgba};
    memcpy(text + TEXT_OWN_COLOUR, colour, sizeof colour);
}

#endif
