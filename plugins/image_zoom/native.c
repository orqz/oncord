// SPDX-License-Identifier: GPL-3.0-or-later
// A lens over the picture in the viewer, while the left button is held on it. It is Phoenix's own
// picture painted again, bigger and cut to a circle, right after Phoenix paints it. So it needs no
// copy, and nothing runs while the button is up.

#include "../../preload/native/quad.h"
#include "native.addr.h"

#define IZ_NAME "ImageZoom"

#ifdef HAVE_PAINT_QUAD_START

#define IZ_WANTED 0x55c        // the viewer: how much you zoomed in, f32. 1: the picture fits
#define IZ_ORIGINAL 1.0011f    // from here on Phoenix shows the original
#define IZ_FRESH_MS 250        // a picture painted later than this after the viewer isn't the viewer's
#define IZ_CLICK_MS 250        // a shorter press that stays in place is a click: Phoenix zooms in
#define IZ_CLICK_PX 4
#define IZ_RING 2
#define IZ_SCALE (WINDOW_SIZE + 0x798)   // f32: a screen pixel for each of these times that, as PAINT_QUAD reads it
#define IZ_SMALLEST 64         // the viewer's picture is bigger, the sender's avatar smaller

#define IZ_TAG_SCROLL 15       // PlatformInput::ScrollWheel
#define IZ_SCROLL_LINES 0x4    // u32: 1 lines, 0 pixels
#define IZ_SCROLL_BY 0x8       // two f32
#define IZ_SCROLL_SHIFT 0x1a
#define IZ_MOVE_AT 0x4         // MouseMove: two f32
#define IZ_MOVE_HELD 0xc       // and the button that's down

typedef void *(*iz_stage_fn)(void *out, uint8_t *viewer, void *place, uint8_t *window, void **cx);
typedef void *(*iz_image_fn)(uint8_t *window, const float *clip, const float *at_, const float *corners, int64_t *image,
    size_t frame, uint32_t grey);

static iz_stage_fn iz_orig_stage;
static iz_image_fn iz_orig_image;

static struct {
    const uint8_t *viewer;
    uint8_t *window;
    void *app;
    uint32_t lo, hi;           // the viewer's entity, to draw it again
    long long painted;
    float at[4];
    int held, shown, moved, changed;
    float x, y, from_x, from_y;
    long long since;
    float zoom, size;
    float set_zoom, set_size;
} iz;

static float iz_between(float a, float lo, float hi) { return a < lo ? lo : a > hi ? hi
                                                                                   : a; }

// For 0 to about a million: oncord.dll has no sqrtf
static float iz_root(float a) {
    if (!(a > 0)) return 0;
    float r = a > 1 ? a : 1;
    for (int i = 0; i < 24; i++) r = (r + a / r) / 2;
    return r;
}

static float iz_number(const char *key, float def, float lo, float hi) {
    const char *s = native_setting(IZ_NAME, key, "number");
    if (!s || *s < '0' || *s > '9') return def;
    float n = 0, unit = 1;
    for (; *s >= '0' && *s <= '9'; s++) n = n * 10 + (float)(*s - '0');
    if (*s == '.')
        for (s++; *s >= '0' && *s <= '9'; s++) n += (float)(*s - '0') * (unit /= 10);
    return iz_between(n, lo, hi);
}

static void iz_read(int again) {
    float zoom = iz_number("zoom", 2, 1, 50), size = iz_number("size", 100, 50, 1000);
    if (again || zoom != iz.set_zoom) iz.zoom = iz.set_zoom = zoom;
    if (again || size != iz.set_size) iz.size = iz.set_size = size;
}

static void iz_redraw(void) {
    if (iz.app && fits(B, APP_NOTIFY)) ((void (*)(void *, uint32_t, uint32_t))at(APP_NOTIFY))(iz.app, iz.lo, iz.hi);
}

static void iz_box(struct quad *q, float x, float y, float side, float round) {
    memset(q, 0, sizeof *q);
    q->x = x, q->y = y, q->w = q->h = side;
    for (int i = 0; i < 4; i++) q->round[i] = round;
}

static float iz_pixel(const uint8_t *window, float at_) {
    float scale;
    memcpy(&scale, window + IZ_SCALE, sizeof scale);
    if (!(scale >= 0.5f && scale <= 8)) scale = 1;
    return (float)(int)(at_ * scale + 1000.5f) / scale - 1000 / scale;
}

static int iz_part(uint8_t *window, const float big[4], const float clip[4], float round, int64_t *image, size_t frame, uint32_t grey) {
    const float corners[4] = {round, round, round, round};
    __atomic_add_fetch(image, 1, __ATOMIC_RELAXED);   // the call takes one over
    return !iz_orig_image(window, clip, big, corners, image, frame, grey);
}

// From `top` to `bottom`, `half` to each side of the pointer. Phoenix moves a part a little when
// its edges aren't on the screen's pixels, and each strip would move by itself.
static int iz_strip(uint8_t *window, const float big[4], float half, float top, float bottom, int64_t *image, size_t frame, uint32_t grey) {
    const float x = iz_pixel(window, iz.x - half), y = iz_pixel(window, top);
    const float clip[4] = {x, y, iz_pixel(window, iz.x + half) - x, iz_pixel(window, bottom) - y};
    return clip[3] <= 0 || iz_part(window, big, clip, 0, image, frame, grey);
}

static void iz_lens(uint8_t *window, const float at_[4], int64_t *image, size_t frame, uint32_t grey) {
    void (*paint)(uint8_t *, struct quad *) = (void (*)(uint8_t *, struct quad *))at(PAINT_QUAD);
    int square = native_setting_on(IZ_NAME, "square", 0);
    float r = iz.size / 2;
    const float big[4] = {iz.x - (iz.x - at_[0]) * iz.zoom, iz.y - (iz.y - at_[1]) * iz.zoom, at_[2] * iz.zoom, at_[3] * iz.zoom};
    const float clip[4] = {iz.x - r, iz.y - r, iz.size, iz.size};
    int inside = clip[0] >= big[0] && clip[1] >= big[1] && clip[0] + iz.size <= big[0] + big[2] && clip[1] + iz.size <= big[1] + big[3];
    struct quad q;
    iz_box(&q, clip[0], clip[1], iz.size, square ? 0 : r);
    q.solid.a = 1;
    paint(window, &q);
    if (square || inside) iz_part(window, big, clip, square ? 0 : r, image, frame, grey);
    else
        // Where the picture ends in the lens, Phoenix would round its corners there. So strips from
        // the top to the middle, and the same below. Each is as wide as the circle is at its outer
        // edge; the next one starts where that misses the circle by 1.5 px, which the ring hides.
        for (float outer = r * r, half = 0, edge = r; outer > 0;) {
            outer -= 3 * r;
            float inner = iz_root(outer);
            if (half > 0 && !(inner > 0 ? iz_strip(window, big, half, iz.y - edge, iz.y - inner, image, frame, grey) && iz_strip(window, big, half, iz.y + inner, iz.y + edge, image, frame, grey) : iz_strip(window, big, half, iz.y - edge, iz.y + edge, image, frame, grey)))
                break;
            edge = inner;
            half = iz_root(r * r - inner * inner);
        }
    iz_box(&q, clip[0], clip[1], iz.size, square ? 0 : r);
    for (int i = 0; i < 4; i++) q.widths[i] = IZ_RING;
    q.border = (struct hsla){0, 0, 0.5f, 1};
    paint(window, &q);
    iz.shown = 1;
}

static void *iz_image(uint8_t *window, const float *clip, const float *at_, const float *corners, int64_t *image, size_t frame, uint32_t grey) {
    if (!iz.painted || window != iz.window) return iz_orig_image(window, clip, at_, corners, image, frame, grey);
    float size[2], p[4];
    memcpy(size, window + WINDOW_SIZE, sizeof size);
    memcpy(p, at_, sizeof p);
    if (oncord_now_ms() - iz.painted > IZ_FRESH_MS) iz.painted = 0;
    // One that you zoomed in to so far that it moves with the mouse has no lens.
    float off = 2 * p[0] + p[2] - size[0];
    int its = iz.painted && off > -3 && off < 3 && p[2] >= IZ_SMALLEST && p[3] >= IZ_SMALLEST && p[2] <= size[0] && p[3] <= size[1];
    if (its) memcpy(iz.at, p, sizeof p);
    int lens = its && iz.held && iz.x >= p[0] && iz.y >= p[1] && iz.x < p[0] + p[2] && iz.y < p[1] + p[3];
    if (lens) __atomic_add_fetch(image, 1, __ATOMIC_RELAXED);
    void *r = iz_orig_image(window, clip, at_, corners, image, frame, grey);
    if (lens) {
        if (!r) iz_lens(window, p, image, frame, grey);
        __atomic_sub_fetch(image, 1, __ATOMIC_RELEASE);   // never the last one: the viewer has the picture
    }
    return r;
}

static void *iz_stage(void *out, uint8_t *viewer, void *place, uint8_t *window, void **cx) {
    if (viewer != iz.viewer) iz_read(1);
    iz.viewer = viewer, iz.window = window;
    iz.app = cx[0], iz.lo = ((uint32_t *)cx)[2], iz.hi = ((uint32_t *)cx)[3];
    iz.painted = oncord_now_ms();
    memset(iz.at, 0, sizeof iz.at);
    // Exactly 1 at this place: it is the zoom, and the picture fits. Then the lens shows the
    // original.
    float *wanted = (float *)(viewer + IZ_WANTED);
    int more = iz.held && *wanted == 1.0f;
    if (more) *wanted = IZ_ORIGINAL;
    void *r = CALL_OUT(iz_orig_stage, out, viewer, place, window, cx);
    if (more && *wanted == IZ_ORIGINAL) *wanted = 1.0f;
    return r;
}

static void iz_scroll(const uint8_t *event) {
    float by[2];
    uint32_t lines;
    memcpy(&lines, event + IZ_SCROLL_LINES, 4);
    memcpy(by, event + IZ_SCROLL_BY, sizeof by);
    float n = by[1] != 0 ? by[1] : by[0];
    n = iz_between(n / (lines ? 3 : 100), -5, 5);
    if (!native_setting_on(IZ_NAME, "invertScroll", 1)) n = -n;
    n *= iz_number("zoomSpeed", 0.5f, 0.1f, 5);
    if (event[IZ_SCROLL_SHIFT]) iz.size = iz_between(iz.size + n * 100, 50, 1000);
    else iz.zoom = iz_between(iz.zoom + n, 1, 50);
    iz.changed = 1;
}

static void iz_let_go(void) {
    iz.held = 0;
    if (iz.shown) iz_redraw();
    else iz.painted = 0;
    if (iz.changed && native_setting_on(IZ_NAME, "saveZoomValues", 1)) {
        char command[48];
        int zoom = (int)(iz.zoom * 100 + 0.5f);
        snprintf(command, sizeof command, "%d.%02d %d", zoom / 100, zoom % 100, (int)(iz.size + 0.5f));
        panel_request(IZ_NAME, command);
    }
    iz.changed = 0;
}

static int iz_event(void *window, uint8_t *event, void *app) {
    (void)app;
    uint32_t tag;
    memcpy(&tag, event, 4);
    if (window != iz.window || !(iz.held || tag == CP_TAG_MOUSE_DOWN)) return 0;
    float to[2];
    if (tag == CP_TAG_MOUSE_DOWN) {
        memcpy(to, event + CP_MOUSE_AT, sizeof to);
        if (event[CP_MOUSE_BUTTON] != CP_LEFT || iz.held || !native_on(IZ_NAME) || to[0] < iz.at[0] || to[1] < iz.at[1] ||
            to[0] >= iz.at[0] + iz.at[2] || to[1] >= iz.at[1] + iz.at[3])
            return 0;
        iz_read(0);
        iz.held = 1, iz.shown = iz.moved = iz.changed = 0;
        iz.x = iz.from_x = to[0], iz.y = iz.from_y = to[1];
        iz.since = oncord_now_ms();
        iz_redraw();
    } else if (tag == CP_TAG_MOUSE_MOVE) {
        if (event[IZ_MOVE_HELD] != CP_LEFT) {
            iz_let_go();
            return 0;
        }
        memcpy(to, event + IZ_MOVE_AT, sizeof to);
        iz.x = to[0], iz.y = to[1];
        float x = to[0] - iz.from_x, y = to[1] - iz.from_y;
        if (x * x + y * y > IZ_CLICK_PX * IZ_CLICK_PX) iz.moved = 1;
        iz_redraw();
    } else if (tag == IZ_TAG_SCROLL && iz.shown) {
        iz_scroll(event);
        iz_redraw();
        return CP_TAKE;
    } else if (tag == CP_TAG_MOUSE_UP && event[CP_MOUSE_BUTTON] == CP_LEFT) {
        // Phoenix gets it, but outside of everything: so it's no click, which would zoom in
        if (iz.shown && (iz.moved || iz.changed || oncord_now_ms() - iz.since >= IZ_CLICK_MS)) {
            to[0] = to[1] = -1;
            memcpy(event + CP_MOUSE_AT, to, sizeof to);
        }
        iz_let_go();
    }
    return 0;
}

#if NATIVE_MAC
// A big value is returned where x8 says: iz_stage gets that as its first argument
__asm__(".text\n"
        ".p2align 2\n"
        ".globl _oncord_iz_stage_thunk\n"
        ".private_extern _oncord_iz_stage_thunk\n"
        "_oncord_iz_stage_thunk:\n"
        "    mov x4, x3\n"
        "    mov x3, x2\n"
        "    mov x2, x1\n"
        "    mov x1, x0\n"
        "    mov x0, x8\n"
        "    b _oncord_iz_stage\n");
void oncord_iz_stage_thunk(void);
__attribute__((used, visibility("hidden"))) void *oncord_iz_stage(void *out, uint8_t *viewer, void *place, uint8_t *window, void **cx) {
    return iz_stage(out, viewer, place, window, cx);
}
#define IZ_DETOUR ((void *)oncord_iz_stage_thunk)
#else
#define IZ_DETOUR ((void *)iz_stage)
#endif

static void iz_install(const struct native_build *b) {
    if (!native_on(IZ_NAME)) return;   // not even a hook while it's off
    int ok = fits(B, PAINT_QUAD) && fits(B, APP_NOTIFY) && !cp_listen(b, iz_event);
    ok = ok && (iz_orig_image = (iz_image_fn)native_hook(b, IZ_IMAGE, (void *)iz_image)) &&
        (iz_orig_stage = (iz_stage_fn)native_hook(b, IZ_STAGE, IZ_DETOUR));
    LOG(IZ_NAME ": %s\n", ok ? "hold a picture in the viewer for the lens" : "couldn't hook");
}
#else
static void iz_install(const struct native_build *b) { (void)b; }
#endif

NATIVE_PLUGIN(image_zoom, "ImageZoom", IZ_BUILDS, IZ_NFN, IZ_NDATA, iz_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&image_zoom)
