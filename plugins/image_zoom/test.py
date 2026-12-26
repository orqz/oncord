# SPDX-License-Identifier: GPL-3.0-or-later
"""ImageZoom: when there's a lens, what it paints, and that a short click and other pictures stay Phoenix's."""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
from native_c import function, run  # noqa: E402

from parity_common import P  # noqa: E402

sm = P["ImageZoom"]
sm.on_command("3.50 240")
assert sm.SETTINGS.get("zoom") == 3.5 and sm.SETTINGS.get("size") == 240
for bad in ("", "x y", "60 100", "2 9", "2"):
    sm.on_command(bad)
assert sm.SETTINGS.get("zoom") == 3.5 and sm.SETTINGS.get("size") == 240

src = (ROOT / "plugins" / "image_zoom" / "native.c").read_text(encoding="utf-8")
pane = (ROOT / "preload" / "native" / "chat_pane.h").read_text(encoding="utf-8")
quad = (ROOT / "preload" / "native" / "quad.h").read_text(encoding="utf-8")
defines = "".join(
    m[0]
    for text, names in ((pane, r"CP_TAG_MOUSE_\w+|CP_MOUSE_AT|CP_MOUSE_BUTTON|CP_LEFT"), (src, r"IZ_[A-Z_]+"))
    for m in re.finditer(rf"^#define (?:{names}) .*\n", text, re.M)
    if "DETOUR" not in m[0]
)
state = re.search(r"^static struct \{\n    const uint8_t \*viewer.*?^\} iz;\n", src, re.M | re.S)[0]
parts = "".join(
    function(src, "iz_" + n)
    for n in "between root number read redraw box pixel part strip lens image stage scroll let_go event".split()
)
code = (
    r"""
#include <assert.h>
#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
"""
    + quad
    + defines
    + r"""
#define WINDOW_SIZE 8
#define CP_TAKE 1
enum { APP_NOTIFY, PAINT_QUAD };
#define B 0
#define fits(b, i) 1
#define CALL_OUT(f, ...) (f)(__VA_ARGS__)
static long long now = 1000;
static long long oncord_now_ms(void) { return now; }
static int on = 1, notified;
static int native_on(const char *n) { (void)n; return on; }
static const char *zoom_ = "2.5", *speed = NULL;
static const char *native_setting(const char *p, const char *k, const char *t) {
    (void)p, (void)t;
    return !strcmp(k, "zoom") ? zoom_ : !strcmp(k, "zoomSpeed") ? speed : NULL;
}
static int square, save = 1;
static int native_setting_on(const char *p, const char *k, int d) { (void)p; return !strcmp(k, "square") ? square : !strcmp(k, "saveZoomValues") ? save : d; }
static char sent[64];
static void panel_request(const char *n, const char *c) { (void)n; strcpy(sent, c); }
static void notify(void *app, uint32_t lo, uint32_t hi) { (void)app; assert(lo == 7 && hi == 1); notified++; }
static int quads, strips;
static float area, last[4], corner;
static void paint_quad(uint8_t *w, struct quad *q) { (void)w, (void)q; quads++; }
static void *at(int i) { return i == PAINT_QUAD ? (void *)paint_quad : (void *)notify; }
static int64_t refs = 1;
"""
    + "typedef void *(*iz_stage_fn)(void *, uint8_t *, void *, uint8_t *, void **);\n"
    "typedef void *(*iz_image_fn)(uint8_t *, const float *, const float *, const float *, int64_t *, size_t, uint32_t);\n"
    + state
    + r"""
static void *paint(uint8_t *w, const float *clip, const float *b, const float *c, int64_t *image, size_t f, uint32_t g) {
    (void)f, (void)g;
    --*image;
    float r = iz.size / 2;
    if (clip != b) {   // the lens, or a strip of it: on whole pixels and inside the circle, or half a pixel outside
        strips++;
        area += clip[2] * clip[3];
        memcpy(last, b, sizeof last);
        corner = c[0];
        float scale, y = fmaxf(fabsf(clip[1] - iz.y), fabsf(clip[1] + clip[3] - iz.y)), half = clip[2] / 2;
        memcpy(&scale, w + IZ_SCALE, 4);
        for (int i = 0; i < 4 && !corner && !square; i++) assert(fabsf(clip[i] * scale - roundf(clip[i] * scale)) < 0.01f);
        assert(square || corner || (hypotf(half, y) < r + 0.75f && fabsf(clip[0] + half - iz.x) < 0.51f));
    }
    return NULL;
}
static iz_image_fn iz_orig_image = paint;
static float seen;
static uint8_t viewer[0x600];
static void *draw(void *o, uint8_t *v, void *p, uint8_t *w, void **cx) { (void)p, (void)w, (void)cx; memcpy(&seen, v + IZ_WANTED, 4); return o; }
static iz_stage_fn iz_orig_stage = draw;
"""
    + parts
    + r"""
static uint8_t window[WINDOW_SIZE + 0x7a0];
static float wanted = 1;
static void frame(int open, float x, float y, float w, float h) {
    struct { void *app; uint32_t lo, hi; } cx = {&cx, 7, 1};
    quads = strips = 0, area = 0;
    memcpy(viewer + IZ_WANTED, &wanted, 4);
    if (open) iz_stage(NULL, viewer, NULL, window, (void **)&cx);
    float now_[1];
    memcpy(now_, viewer + IZ_WANTED, 4);
    assert(now_[0] == wanted);
    float b[4] = {x, y, w, h};
    refs = 2;   // the viewer's, and the one the call takes
    iz_image(window, b, b, b, &refs, 0, 0);
    assert(refs == 1);
}
static float up[2];
static int mouse(uint32_t tag, float x, float y) {
    uint8_t e[0x40] = {0};
    float p[2] = {x, y};
    memcpy(e, &tag, 4);
    memcpy(e + (tag == CP_TAG_MOUSE_MOVE ? IZ_MOVE_AT : CP_MOUSE_AT), p, 8);
    e[tag == CP_TAG_MOUSE_MOVE ? IZ_MOVE_HELD : CP_MOUSE_BUTTON] = CP_LEFT;
    int r = iz_event(window, e, NULL);
    memcpy(up, e + CP_MOUSE_AT, 8);
    return r;
}
static int scroll(float lines, int shift) {
    uint8_t e[0x40] = {IZ_TAG_SCROLL};
    e[IZ_SCROLL_LINES] = 1, e[IZ_SCROLL_SHIFT] = (uint8_t)shift;
    memcpy(e + IZ_SCROLL_BY + (shift ? 0 : 4), &lines, 4);
    return iz_event(window, e, NULL);
}
int main(void) {
    float size[2] = {1600, 1000}, scale = 1.25f;
    memcpy(window + IZ_SCALE, &scale, 4);
    memcpy(window + WINDOW_SIZE, size, 8);

    // no viewer: nothing, whatever is clicked
    frame(0, 300, 200, 1000, 600);
    assert(!mouse(CP_TAG_MOUSE_DOWN, 800, 500) && !iz.held && !notified);

    // held on the viewer's picture: the lens, and the original
    frame(1, 300, 200, 1000, 600);
    assert(!strips && seen == 1);
    mouse(CP_TAG_MOUSE_DOWN, 700, 400);
    assert(iz.held && notified == 1);
    frame(1, 300, 200, 1000, 600);
    assert(quads == 2 && strips == 1 && corner == 50 && area == 100 * 100 && seen > 1.001f && iz.shown);
    assert(last[0] == 700 - 400 * 2.5f && last[1] == 400 - 200 * 2.5f && last[2] == 2500 && last[3] == 1500);
    // a short click is Phoenix's
    now += 100;
    mouse(CP_TAG_MOUSE_UP, 700, 400);
    assert(up[0] == 700 && !iz.held && !*sent);

    // the wheel, and a long press isn't a click
    frame(1, 300, 200, 1000, 600);
    assert(!scroll(3, 0));
    mouse(CP_TAG_MOUSE_DOWN, 700, 400);
    frame(1, 300, 200, 1000, 600);
    assert(scroll(3, 0) == CP_TAKE && iz.zoom == 3 && scroll(6, 1) == CP_TAKE && iz.size == 200);
    now += 300;
    mouse(CP_TAG_MOUSE_UP, 700, 400);
    assert(up[0] == -1 && !strcmp(sent, "3.00 200"));

    // outside of the picture, on another picture, or zoomed in too far: none
    mouse(CP_TAG_MOUSE_DOWN, 100, 400);
    assert(!iz.held);
    mouse(CP_TAG_MOUSE_DOWN, 700, 400);
    frame(1, 310, 200, 1000, 600);
    assert(!strips);
    frame(1, -200, 0, 2000, 900);
    assert(!strips);
    wanted = 2.5f;
    frame(1, 300, 200, 1000, 600);
    assert(strips && seen == 2.5f);   // Phoenix has the original already
    wanted = 1;

    // closed while held: the click isn't touched, and pictures cost nothing again
    mouse(CP_TAG_MOUSE_UP, 700, 400);
    frame(1, 300, 200, 1000, 600);
    mouse(CP_TAG_MOUSE_DOWN, 700, 400);
    now += 300;
    frame(0, 300, 200, 1000, 600);
    assert(!strips && !iz.painted);
    mouse(CP_TAG_MOUSE_UP, 700, 400);
    assert(up[0] == 700 && !iz.held);

    // where the picture ends in the lens: strips, or Phoenix would round the picture's own corner
    frame(1, 300, 200, 1000, 600);
    mouse(CP_TAG_MOUSE_DOWN, 310, 400);
    frame(1, 300, 200, 1000, 600);
    assert(strips > 10 && strips < 80 && !corner && area > 0.95f * 3.1416f * 100 * 100 && area < 1.02f * 3.1416f * 100 * 100);
    mouse(CP_TAG_MOUSE_UP, 310, 400);

    square = 1;
    frame(1, 300, 200, 1000, 600);
    mouse(CP_TAG_MOUSE_DOWN, 700, 400);
    frame(1, 300, 200, 1000, 600);
    assert(strips == 1 && area == 200 * 200);
    puts("ok");
    return 0;
}
"""
)
assert run(code).strip() == "ok"
print("ImageZoom ok")
