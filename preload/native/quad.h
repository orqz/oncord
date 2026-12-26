// SPDX-License-Identifier: GPL-3.0-or-later
// A box as gpui's Window::paint_quad takes it (PAINT_QUAD in build.h), the same on every system.
#ifndef ONCORD_QUAD_H
#define ONCORD_QUAD_H

struct hsla {
    float h, s, l, a;
};

struct quad {                           // gpui's PaintQuad
    uint32_t border_style;
    uint32_t kind;                      // 0: `solid`, 1: from c0 to c1
    uint32_t space;                     // which colours lie in between: 0 for sRGB
    struct hsla solid;
    float angle;                        // degrees, 0 is up, as in CSS
    struct hsla c0;
    float at0;
    struct hsla c1;
    float at1;
    uint32_t pad;
    float x, y, w, h;
    float round[4], widths[4];          // clockwise, from the top left corner and from the top
    struct hsla border;
};
_Static_assert(sizeof(struct quad) == 0x8c && offsetof(struct quad, x) == 0x4c && offsetof(struct quad, border) == 0x7c, "PaintQuad");

#endif
