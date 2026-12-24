// SPDX-License-Identifier: GPL-3.0-or-later
// Gradients of themes: one behind the whole window. Phoenix paints every box through PAINT_QUAD. A box in a colour
// that has a gradient (the "@" lines of native-palette.txt, core/gradients.py) gets the piece of it that belongs
// where the box is, so boxes side by side fit together.

// Phoenix's drawing library has two colours per box. For more, boxes go on top of each other: the first from colour 1
// to 2, the next from see-through to colour 3, and so on.

#if defined(HAVE_THEME_START) && defined(HAVE_PAINT_QUAD_START)
#include "native.software.c"
#define GRADIENTS 16
#define GRADIENT_STOPS 6
#define WINDOW_OPACITY (WINDOW_SIZE + 0x794)   // of what is being painted: the same distance on every system
struct hsla {
    float h, s, l, a;
};
struct gradient {
    uint32_t rgb;                       // the colour that stands for it, 0xRRGGBB
    float light;                        // and its lightness
    float x, y;                         // which way it goes, a unit vector
    int n;
    struct hsla c[GRADIENT_STOPS];
    float at[GRADIENT_STOPS];           // 0 to 1
    float steps;                        // how many colours a screen can show along it, about
};
static struct gradient gradients[GRADIENTS];   // only the UI thread uses them
static int ngradients;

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
static void (*orig_paint_quad)(uint8_t *window, struct quad *q);

// oncord.dll has no C library, so no <math.h>
static float gr_abs(float a) { return a < 0 ? -a : a; }
static float gr_min(float a, float b) { return a < b ? a : b; }
static float gr_max(float a, float b) { return a > b ? a : b; }

// The angle of (x, y) in degrees, to a few millionths
static float gr_angle(float y, float x) {
    float a = gr_abs(x), b = gr_abs(y), big = gr_max(a, b);
    if (!(big > 0)) return 0;
    float r = gr_min(a, b) / big, more = 0;
    if (r > 0.4142136f) {   // over 22.5 degrees: measured from 45
        r = (r - 1) / (r + 1);
        more = 45;
    }
    float z = r * r;
    r = r * (1 - z * (1.0f / 3 - z * (1.0f / 5 - z * (1.0f / 7 - z * (1.0f / 9 - z * (1.0f / 11 - z / 13)))))) * 57.29578f + more;
    if (b > a) r = 90 - r;
    if (x < 0) r = 180 - r;
    return y < 0 ? -r : r;
}

static float gr_channel(struct hsla c, float k) {
    k += c.h * 12;
    if (k >= 12) k -= 12;
    float up = gr_min(gr_min(k - 3, 9 - k), 1);
    return c.l - c.s * gr_min(c.l, 1 - c.l) * gr_max(up, -1);
}
static uint32_t gr_rgb(struct hsla c) {
    return (uint32_t)(gr_channel(c, 0) * 255 + 0.5f) << 16 | (uint32_t)(gr_channel(c, 8) * 255 + 0.5f) << 8 |
        (uint32_t)(gr_channel(c, 4) * 255 + 0.5f);
}
static struct hsla gr_hsla(uint32_t rgb) {
    float c[4];
    cr_hsla(rgb << 8 | 0xff, c);
    return (struct hsla){c[0], c[1], c[2], c[3]};
}

// The rest of a line, "x y rrggbb@place rrggbb@place ...", for the colour rgba. x and y: which way, in 1/10000.
// The places are in 1/1000 of the way.
static void gr_read(const char *s, uint32_t rgba) {
    const char *y = strchr(s, ' ');
    if (ngradients == GRADIENTS || !y) return;
    struct gradient g = {.rgb = rgba >> 8, .light = gr_hsla(rgba >> 8).l, .x = atoi(s) / 10000.0f, .y = atoi(y + 1) / 10000.0f};
    float long_ = g.x * g.x + g.y * g.y;
    if (!(long_ > 0.99f && long_ < 1.01f)) return;
    for (s = strchr(y + 1, ' '); s && g.n < GRADIENT_STOPS; s = strchr(s + 1, ' ')) {
        char *end;
        unsigned long long rgb = strtoull(s + 1, &end, 16);
        if (end != s + 7 || *end != '@') return;
        float at_ = atoi(end + 1) / 1000.0f;
        if (at_ < -10 || at_ > 10 || (g.n && at_ < g.at[g.n - 1])) return;
        g.c[g.n] = gr_hsla((uint32_t)rgb);
        g.at[g.n++] = at_;
    }
    if (g.n < 2) return;
    g.steps = 1;
    for (int k = 0; k < g.n - 1; k++)
        for (int c = 0; c < 3; c++) {
            float step = gr_abs(gr_channel(g.c[k], (float)(c * 8 % 12)) - gr_channel(g.c[k + 1], (float)(c * 8 % 12))) * 255;
            g.steps = gr_max(g.steps, step / gr_max(g.at[k + 1] - g.at[k], 0.0001f));
        }
    gradients[ngradients++] = g;
}

static const struct gradient *gr_of(struct hsla c) {
    uint32_t rgb = 0;
    int have = 0;
    for (int i = 0; i < ngradients; i++) {
        if (gr_abs(gradients[i].light - c.l) > 0.003f) continue;   // most colours stop here
        if (!have++) rgb = gr_rgb(c);
        if (rgb == gradients[i].rgb) return &gradients[i];
    }
    return NULL;
}

// How far along the gradient a place in the window is
static float gr_along(const struct gradient *g, const float size[2], float x, float y) {
    float len = gr_abs(size[0] * g->x) + gr_abs(size[1] * g->y);
    return ((x - size[0] / 2) * g->x + (y - size[1] / 2) * g->y) / len + 0.5f;
}

// Its colour there, for what is too small to show more than one
static struct hsla gr_there(const struct gradient *g, float t, float alpha) {
    int k = 0;
    while (k < g->n - 2 && t > g->at[k + 1]) k++;
    float far = g->at[k + 1] - g->at[k], p = far > 0 ? (t - g->at[k]) / far : 1;
    p = gr_max(0, gr_min(1, p));
    uint32_t rgb = 0;
    for (int c = 0; c < 3; c++) {
        float a = gr_channel(g->c[k], (float)(c * 8 % 12)), b = gr_channel(g->c[k + 1], (float)(c * 8 % 12));
        rgb = rgb << 8 | (uint32_t)((a + (b - a) * p) * 255 + 0.5f);
    }
    struct hsla out = gr_hsla(rgb);
    out.a = alpha;
    return out;
}

// Phoenix writes into the box it's given
static void gr_put(uint8_t *window, struct quad q) { orig_paint_quad(window, &q); }

static void gr_paint(uint8_t *window, const struct quad *q, const struct gradient *g, const float size[2]) {
    // the shader measures a box corner to corner: its angle depends on the box's shape, ours mustn't
    float angle = (q->w > q->h ? gr_angle(g->y * q->w / q->h, g->x) : gr_angle(g->y, g->x * q->h / q->w)) + 90;
    float len = gr_abs(size[0] * g->x) + gr_abs(size[1] * g->y), side = gr_abs(g->x) > gr_abs(g->y) ? q->w : q->h;
    float mid = gr_along(g, size, q->x + q->w / 2, q->y + q->h / 2);
    float half = (gr_abs(q->w * g->x) + gr_abs(q->h * g->y)) / 2 / len;
    int first = 0, last = g->n - 2;         // only the colours that reach the box
    while (first < last && g->at[first + 1] <= mid - half) first++;
    while (last > first && g->at[last] >= mid + half) last--;
    for (int k = first; k <= last; k++) {
        struct quad p = *q;
        p.kind = 1;
        p.space = 0;
        p.angle = angle < 0 ? angle + 360 : angle;
        p.c0 = g->c[k == first ? k : k + 1];
        p.c1 = g->c[k + 1];
        p.c0.a = k == first ? q->solid.a : 0;
        p.c1.a = q->solid.a;
        p.at0 = (g->at[k] - mid) * len / side + 0.5f;
        p.at1 = (g->at[k + 1] - mid) * len / side + 0.5f;
        if (p.at1 - p.at0 < 0.0001f) p.at1 = p.at0 + 0.0001f;
        p.pad = 0;
        if (k < last) memset(p.widths, 0, sizeof p.widths);   // its border goes on top
        orig_paint_quad(window, &p);
    }
}

// Without a graphics card a gradient costs about five times as much as one colour, for which Phoenix has a short cut.
// So there a big box is many small ones in one colour each, a step or so from the next. Only the corners and the lines
// around it are drawn as above. 1: done.
#define PIECES_FROM 20000   // px of a box: a smaller one isn't worth it
#define PIECES_STEPS 128    // more colours than this: pieces that are two or more steps apart
static int gr_paint_pieces(uint8_t *window, const struct quad *q, const struct gradient *g, const float size[2], int border) {
    float seen;
    memcpy(&seen, window + WINDOW_OPACITY, sizeof seen);
    // they overlap, which would show while something fades in. A hard edge between two colours needs the real thing
    if (!(q->w * q->h >= PIECES_FROM) || !(q->solid.a > 0.999f) || !(seen > 0.999f) || g->steps > PIECES_STEPS * 4) return 0;
    float edge = 0;   // the corners' height, twice: the shader looks for a corner in a box's own half
    for (int i = 0; i < 4; i++) edge = gr_max(edge, gr_max(q->round[i], border ? q->widths[i] : 0));
    edge = (float)(int)(edge * 2 + 0.99f);
    if (!(q->h > edge * 2 + 8) || !(q->w > edge * 2)) return 0;

    // what of it is in the window, a little into the ends that go on top
    float x0 = gr_max(q->x, 0), x1 = gr_min(q->x + q->w, size[0]);
    float y0 = gr_max(edge > 0 ? q->y + edge - 1 : q->y, 0), y1 = gr_min(edge > 0 ? q->y + q->h - edge + 1 : q->y + q->h, size[1]);
    float steps = gr_min(g->steps, PIECES_STEPS), len = gr_abs(size[0] * g->x) + gr_abs(size[1] * g->y);
    float along = g->x * steps / len, down = gr_abs(g->y) * steps / len;   // steps per px
    float high = (float)(int)gr_max(8, gr_min(1 / gr_max(down, 0.0001f), size[1]));
    struct quad p = *q;
    p.border.a = 0;
    memset(p.widths, 0, sizeof p.widths);
    memset(p.round, 0, sizeof p.round);
    for (float y = y0 > 0 ? (float)(int)(y0 / high) * high : 0; y < y1; y += high) {   // rows at the same places in every box
        float at0 = gr_along(g, size, 0, y + high / 2) * steps;   // in steps, at the window's left
        float x = x0;
        int k = (int)(at0 + x0 * along + 1000) - 1000;   // rounded down
        p.y = gr_max(y, y0);
        p.h = gr_min(y + high + 1, y1) - p.y;
        while (x < x1) {
            float next = gr_abs(along) < 0.0001f ? x1 : ((float)(along > 0 ? k + 1 : k) - at0) / along;
            next = next < x1 ? (float)(int)(next + 0.5f) : x1;
            if (next > x) {
                p.solid = gr_there(g, ((float)k + 0.5f) / steps, 1);
                p.x = x;
                p.w = gr_min(next + 1, x1) - x;   // the next ones go over the edges, so there is no gap at any scale
                gr_put(window, p);
                x = next;
            }
            k += along > 0 ? 1 : -1;
        }
    }
    if (!(edge > 0)) return 1;
    for (int side = 1; border && side < 4; side += 2) {   // the lines right and left
        if (!(q->widths[side] > 0)) continue;
        p.solid = q->border;
        p.x = side == 1 ? q->x + q->w - q->widths[1] : q->x;
        p.w = q->widths[side];
        p.y = q->y + edge;
        p.h = q->h - edge * 2;
        gr_put(window, p);
    }
    p = *q;   // both ends
    p.h = edge;
    p.round[2] = p.round[3] = p.widths[2] = 0;
    gr_paint(window, &p, g, size);
    p = *q;
    p.y = q->y + q->h - edge;
    p.h = edge;
    p.round[0] = p.round[1] = p.widths[0] = 0;
    gr_paint(window, &p, g, size);
    return 1;
}

static void paint_quad_hook(uint8_t *window, struct quad *q) {
    if (!ngradients || q->kind > 1 || !(q->w > 0) || !(q->h > 0)) {
        orig_paint_quad(window, q);
        return;
    }
    float size[2];
    memcpy(size, window + WINDOW_SIZE, sizeof size);
    int border = q->border.a > 0 && (q->widths[0] > 0 || q->widths[1] > 0 || q->widths[2] > 0 || q->widths[3] > 0);
    const struct gradient *edge = border ? gr_of(q->border) : NULL;
    const struct gradient *g = q->kind || !(q->solid.a > 0) ? NULL : gr_of(q->solid);
    const struct gradient *from = q->kind ? gr_of(q->c0) : NULL, *to = q->kind ? gr_of(q->c1) : NULL;
    if (!(size[0] >= 1 && size[1] >= 1 && size[0] < 100000 && size[1] < 100000) || (!edge && !g && !from && !to)) {
        orig_paint_quad(window, q);
        return;
    }
    struct quad p = *q;
    float t = edge || from || to ? gr_along(edge ? edge : from ? from
                                                               : to,
                                       size, q->x + q->w / 2, q->y + q->h / 2)
                                 : 0;
    if (edge) p.border = gr_there(edge, t, q->border.a);      // the ring that cuts a status dot out
    if (from) p.c0 = gr_there(from, t, q->c0.a);              // where a list fades out
    if (to) p.c1 = gr_there(to, t, q->c1.a);
    if (g && software() && gr_paint_pieces(window, &p, g, size, border)) return;
    if (g) gr_paint(window, &p, g, size);
    else orig_paint_quad(window, &p);
}

static void install_gradients(void) {
    if (!fits(B, PAINT_QUAD) || !(orig_paint_quad = hook(at(PAINT_QUAD), PAINT_QUAD_START, sizeof PAINT_QUAD_START, (void *)paint_quad_hook)))
        fprintf(stderr, "[oncord] QuickCSS: no gradients in Phoenix %s, one colour instead\n", B->version);
}
#else
static int ngradients;
static int software_news(int gradients) {
    (void)gradients;
    return 0;
}
static void gr_read(const char *s, uint32_t rgba) {
    (void)s;
    (void)rgba;
}
static void install_gradients(void) {}
#endif
