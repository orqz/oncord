# SPDX-License-Identifier: GPL-3.0-or-later
"""QuickCSS's native half, compiled on its own: the colours reach each kind of theme Phoenix has (a built-in one, a whole
theme in an Arc, colours in an Arc), and Phoenix's own come back. ClientTheme and Themes go the same way."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from native_c import THEME, function, run

ROOT = pathlib.Path(__file__).resolve().parents[2]
GRADIENT = (pathlib.Path(__file__).parent / "native.gradient.c").read_text(encoding="utf-8")
SOFTWARE = '#include "native.software.c"\n'  # asks for the graphics card: here the test says
assert SOFTWARE in GRADIENT
SRC = (pathlib.Path(__file__).parent / "native.c").read_text(encoding="utf-8")

HARNESS = r"""
#include <assert.h>
#include <stdint.h>
#include <string.h>
#define LOG(...) ((void)fprintf(stderr, __VA_ARGS__))
#undef _WIN32   // the timer of Linux and macOS, on Windows too: its own is in windows/native_win.h
#define HAVE_THEME_START
enum { THEME, SYNC_THEMES, REFRESH, APP_NOTIFY };
static uint8_t *at(int i);
static int can_tell = 1;
#define fits(b, i) can_tell
#define hook(fn, start, n, with) ((void)(start), NULL)
#define hook_call(fn, start, n, with) ((void)(start), NULL)
static const uint8_t THEME_START[16];
struct str { const char *p; size_t n; };
static struct { const char *version; uintptr_t token_names; uint32_t ntokens; uint64_t tokens_fnv; uintptr_t themes; }
    build = {.version = "test", .ntokens = 752}, *B = &build;
static uint8_t *base;
#define RD_MAX_VIEWS 3
static void (*tick)(void);
static int synced, refreshed, woken;
static void rd_set_notify(void *fn) { (void)fn; }
static void rd_start(void) {}
static int rd_on_tick(void (*fn)(void)) { tick = fn; return 0; }
static void rd_redraw(int slot) { (void)slot; woken++; }
static int ngradients;
static char gradient_read[200];
static void gr_read(const char *s, uint32_t rgba) { ngradients++; snprintf(gradient_read, sizeof gradient_read, "%08x %s", rgba, s); }
static void install_gradients(void) {}
static int no_card;
static int software_news(int gradients) { return gradients && no_card && !--no_card; }
"""

MAIN = r"""
static struct { uint8_t before[64]; uint8_t themes[4][0xc28]; uint8_t after[0xc28]; } data;
static struct str names[752];
static uint64_t theme[26];   // a ManaTheme: the colours' tag and pointer at +0x10, what they came from at +0x20
static uint32_t sync_themes(void *next, void *app) { assert(!next && app == &data && !refreshed); return ++synced; }
static void refresh(void *app) { assert(app == &data); refreshed++; }
static uint8_t *at(int i) { return i == SYNC_THEMES ? (uint8_t *)sync_themes : i == REFRESH ? (uint8_t *)refresh : NULL; }
static uint8_t *phoenix(void *cx) { (void)cx; return (uint8_t *)theme; }
static uint32_t *builtin(int i) { return (uint32_t *)(data.themes[i] + 0x60); }
static void use(uint64_t tag, void *p) { theme[2] = tag; theme[3] = (uintptr_t)p; theme[4] = ~0ull; }
static void write_palette(const char *text) {
    static int n;
    FILE *f = fopen(palette_path, "wb");
    fputs(text, f);
    fclose(f);
    palette_mtime.tv_sec = ++n;   // so the next look sees a change
}
static void set_palette(const char *text) {
    write_palette(text);
    palette_load();
}
int main(int argc, char **argv) {
    (void)argc;
    snprintf(palette_path, sizeof palette_path, "%s", argv[1]);
    static char text[752][8];
    for (int i = 0; i < 752; i++) names[i] = (struct str){text[i], (size_t)snprintf(text[i], 8, "t%d", i)};
    base = (uint8_t *)&data;
    build.token_names = (uintptr_t)names - (uintptr_t)base;
    build.themes = (uintptr_t)data.themes - (uintptr_t)base;
    for (int k = 0; k < 4; k++)
        for (int i = 0; i < 752; i++) builtin(k)[i] = 0x1000 * (k + 1) + i;
    memset(data.before, 0xee, sizeof data.before);
    memset(data.after, 0xee, sizeof data.after);
    orig_theme = phoenix;

    // every built-in theme, the first and last colours too, and nothing beside them
    set_palette("t0\t010203ff\nt25\t2a1f3dff\nt751\t0a0b0cff\nnope\t11111111\n");
    for (int k = 0; k < 4; k++) {
        use(0, builtin(k));
        assert(theme_hook(NULL) == (uint8_t *)theme);
        assert(builtin(k)[0] == 0x010203ff && builtin(k)[25] == 0x2a1f3dff && builtin(k)[751] == 0x0a0b0cff);
        assert(builtin(k)[1] == 0x1000u * (k + 1) + 1);
        assert(*(uint32_t *)(data.themes[k] + 0x5c) == 0 && *(uint32_t *)(data.themes[k] + 0xc20) == 0);
    }
    for (size_t i = 0; i < sizeof data.after; i++) assert(data.after[i] == 0xee);
    for (size_t i = 0; i < sizeof data.before; i++) assert(data.before[i] == 0xee);

    // both kinds of Arc; many of them, and the built-in themes still know their own colours
    static uint32_t arcs[9][1024];
    for (int k = 0; k < 9; k++) {
        int off = k % 2 ? 0x70 / 4 : 0x10 / 4;
        for (int i = 0; i < 752; i++) arcs[k][off + i] = 7;
        use(k % 2 ? 1 : 2, arcs[k]);
        theme_hook(NULL);
        assert(arcs[k][off] == 0x010203ff && arcs[k][off + 25] == 0x2a1f3dff && arcs[k][off + 1] == 7);
        assert(!arcs[k][0] && !arcs[k][off - 1] && !arcs[k][off + 752]);
    }

    // colours Phoenix worked out from a theme we had coloured: its own come back, not the tint
    static uint32_t worked_out[1024];
    memcpy(worked_out + 4, builtin(2), 752 * 4);
    use(2, worked_out);
    theme[4] = 0;
    theme[5] = (uintptr_t)builtin(2);
    theme_hook(NULL);
    assert(worked_out[4 + 25] == 0x2a1f3dff);

    // another colour, then none: Phoenix's own again
    set_palette("t25\tff0000ff\n");
    theme_hook(NULL);
    assert(worked_out[4 + 25] == 0xff0000ff && worked_out[4] == 0x3000);
    set_palette("");
    theme_hook(NULL);
    for (int i = 0; i < 752; i++) assert(worked_out[4 + i] == 0x3000u + i);
    for (int k = 0; k < 4; k++) {
        use(0, builtin(k));
        theme_hook(NULL);
        for (int i = 0; i < 752; i++) assert(builtin(k)[i] == 0x1000u * (k + 1) + i);
    }

    // never a fixed table elsewhere, nor a tag we don't know
    static const uint32_t fixed[752] = {5};
    set_palette("t0\t010203ff\n");
    use(0, (void *)fixed);
    theme_hook(NULL);
    use(0, data.after + 0x60);   // right after the last theme
    theme_hook(NULL);
    use(0, data.themes[1] + 0x64);
    theme_hook(NULL);
    use(3, worked_out);
    theme_hook(NULL);
    use(0, NULL);
    theme_hook(NULL);
    assert(fixed[0] == 5 && data.after[0x60] == 0xee && builtin(1)[1] == 0x2001 && worked_out[4] == 0x3000);

    // Phoenix is told once per change, after the colours are in, and never without one
    use(0, builtin(0));
    theme_hook(&data);
    assert(tick && !synced);
    tick();
    assert(!synced && !refreshed && !woken);
    write_palette("t3\t0a0b0cff\n");
    tick();
    assert(synced == 1 && refreshed == 1 && woken == RD_MAX_VIEWS && builtin(0)[3] == 0x0a0b0cff);
    for (int i = 0; i < 5; i++) tick(), theme_hook(&data);
    assert(synced == 1 && refreshed == 1 && woken == RD_MAX_VIEWS);
    // a gradient goes with the colour of its token, and away with it
    synced = refreshed = 0;
    write_palette("t3\t0a0b0cff\n@t3\t0 10000 000000@0 ffffff@1000\n@t4\t0 10000 000000@0 ffffff@1000\n");
    tick();
    assert(ngradients == 1 && !strcmp(gradient_read, "0a0b0cff 0 10000 000000@0 ffffff@1000") && npalette == 1);
    no_card = 1;   // no graphics card, it turns out: everything again, once
    synced = refreshed = 0;
    tick();
    assert(synced == 1 && refreshed == 1);
    tick();
    assert(synced == 1 && refreshed == 1);
    synced = refreshed = 0;
    write_palette("t3\t0a0b0cff\n");
    tick();
    assert(!ngradients);
    can_tell = 0;   // a Phoenix without them: the colours still change
    write_palette("");
    tick();
    assert(synced == 1 && refreshed == 1 && builtin(0)[3] == 0x1003);
    puts("ok");
    return 0;
}
"""


# Phoenix's box shader in C: what is drawn is put together at a few places in each box, and has to be the window's
# gradient there, whatever the box's shape.
BOXES = (
    r"""
#include <assert.h>
#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define HAVE_THEME_START
#define HAVE_PAINT_QUAD_START
#define WINDOW_SIZE 8
enum { PAINT_QUAD };
static const uint8_t PAINT_QUAD_START[16];
static struct { const char *version; } build = {"test"}, *B = &build;
#define fits(b, i) 0
#define at(i) NULL
#define hook(fn, start, n, with) ((void)(start), (void)(with), NULL)
"""
    + function((ROOT / "preload" / "native" / "chat_rows.h").read_text(encoding="utf-8"), "cr_hsla")
    + "\n"
    + GRADIENT.replace(SOFTWARE, "static int none;\nstatic int software(void) { return none; }\n")
    + r"""
#define MOST 6000
static struct quad got[MOST];
static int ngot;
static void phoenix(uint8_t *window, struct quad *q) {
    (void)window;
    assert(ngot < MOST);
    got[ngot++] = *q;
    memset(q, 0x55, sizeof *q);   // Phoenix uses the box up
}

static void shader(const struct quad *q, float x, float y, double rgba[4]) {
    double angle = fmod(q->angle, 360) * M_PI / 180 - M_PI / 2, dx = cos(angle), dy = sin(angle), w = q->w, h = q->h;
    if (w > h) dy *= h / w;
    else dx *= w / h;
    double t = ((x - q->x - w / 2) * dx + (y - q->y - h / 2) * dy) / sqrt(dx * dx + dy * dy);
    t = fabs(dx) > fabs(dy) ? (t + w / 2) / w : (t + h / 2) / h;
    t = fmin(1, fmax(0, (t - q->at0) / (q->at1 - q->at0)));
    for (int c = 0; c < 3; c++) {
        float k = (float)(c * 8 % 12);
        rgba[c] = gr_channel(q->c0, k) * (1 - t) + gr_channel(q->c1, k) * t;
    }
    rgba[3] = q->c0.a * (1 - t) + q->c1.a * t;
}

// As CSS has it: corner to corner
static void wanted(double angle, const uint32_t *rgb, const double *place, int n, double w, double h, double x, double y, double out[3]) {
    double a = (angle + 0.03) * M_PI / 180, dx = sin(a), dy = -cos(a);
    double t = ((x - w / 2) * dx + (y - h / 2) * dy) / (fabs(w * dx) + fabs(h * dy)) + 0.5;
    int k = 0;
    while (k < n - 2 && t > place[k + 1]) k++;
    double p = fmin(1, fmax(0, (t - place[k]) / (place[k + 1] - place[k])));
    for (int c = 0; c < 3; c++) out[c] = ((rgb[k] >> (16 - 8 * c) & 255) * (1 - p) + (rgb[k + 1] >> (16 - 8 * c) & 255) * p) / 255;
}

// The colour at a place once everything in got is drawn
static void drawn(float x, float y, double seen[3]) {
    for (int k = 0; k < ngot; k++) {
        const struct quad *p = &got[k];
        if (x < p->x || y < p->y || x > p->x + p->w || y > p->y + p->h) continue;
        double c[4] = {gr_channel(p->solid, 0), gr_channel(p->solid, 8), gr_channel(p->solid, 4), p->solid.a};
        if (p->kind) shader(p, x, y, c);
        for (int j = 0; j < 3; j++) seen[j] = seen[j] * (1 - c[3]) + c[j] * c[3];
    }
}

// Without a graphics card: big boxes in pieces, with the same colours, without gaps, and with their corners and lines
static void pieces(uint8_t *window, float *opacity) {
    static const uint32_t rgb[] = {0x0b3038, 0x1f2c63, 0x43206a};
    static const double place[] = {0, 0.5, 1};
    static const float box[][4] = {{0, 0, 1280, 720}, {300, 0, 980, 720}, {500.5f, 300.25f, 600, 380}, {-50, 500, 400, 400}, {40, 600, 1100, 58}};
    none = 1;
    for (int angle = 0; angle < 360; angle += 15) {
        char line[200];
        double a = (angle + 0.03) * M_PI / 180;
        snprintf(line, sizeof line, "%.0f %.0f 0b3038@0 1f2c63@500 43206a@1000", sin(a) * 10000, -cos(a) * 10000);
        ngradients = 0;
        gr_read(line, 0x1f2c63ff);
        for (size_t i = 0; i < sizeof box / sizeof *box; i++) {
            struct quad q = {.x = box[i][0], .y = box[i][1], .w = box[i][2], .h = box[i][3], .solid = gr_hsla(0x1f2c63)};
            if (i >= 2) {
                for (int k = 0; k < 4; k++) q.round[k] = 8, q.widths[k] = 1;
                q.border = gr_hsla(0xffffff);
            }
            struct quad was = q;
            ngot = 0;
            paint_quad_hook(window, &q);
            assert(ngot >= 3 && ngot < 2500);
            int ends = 0;
            for (int k = 0; k < ngot; k++) {
                if (got[k].round[0] > 0 || got[k].round[2] > 0) ends++;
                else assert(!got[k].kind && got[k].solid.a == 1 && !(got[k].border.a > 0));
                assert(got[k].x >= was.x && got[k].y >= was.y && got[k].x + got[k].w <= was.x + was.w + 0.01f && got[k].y + got[k].h <= was.y + was.h + 0.01f);
            }
            assert(i < 2 ? !ends : ends >= 2);
            for (int p = 0; p < 1600; p++) {
                float x = was.x + 1.5f + (was.w - 3) * (float)(p % 40) / 39, y = was.y + 1.5f + (was.h - 3) * (float)(p / 40) / 39;
                if (x < 0 || y < 0 || x > 1280 || y > 720) continue;
                double seen[3] = {9, 9, 9}, want[3];
                drawn(x, y, seen);
                wanted(angle, rgb, place, 3, 1280, 720, x, y, want);
                for (int j = 0; j < 3; j++)
                    if (fabs(seen[j] - want[j]) > 3.0 / 255) {
                        printf("pieces: angle %d box %zu at %g %g: %g, not %g\n", angle, i, x, y, seen[j], want[j]);
                        exit(1);
                    }
            }
            if (i == 2) {   // its line on the left and on the right
                for (int k = 0; k < 2; k++) {
                    double seen[3] = {0, 0, 0};
                    drawn(k ? was.x + was.w - 0.5f : was.x + 0.5f, was.y + was.h / 2, seen);
                    assert(seen[0] > 0.99 && seen[1] > 0.99);
                }
            }
        }
    }
    // a small box, one that fades in or is see-through, and a hard edge: drawn as they are elsewhere
    for (int i = 0; i < 4; i++) {
        struct quad q = {.w = i ? 1000 : 100, .h = i ? 700 : 100, .solid = gr_hsla(0x1f2c63)};
        *opacity = i == 1 ? 0.5f : 1;
        if (i == 2) q.solid.a = 0.5f;
        if (i == 3) {
            ngradients = 0;
            gr_read("0 10000 000000@0 000000@500 ffffff@500 ffffff@1000", 0x1f2c63ff);
        }
        ngot = 0;
        paint_quad_hook(window, &q);
        assert(ngot <= 3 && got[0].kind == 1);
    }
    none = 0;
}

int main(void) {
    static float mem[(8 + 0x794) / 4 + 1] = {0, 0, 1280, 720};
    uint8_t *window = (uint8_t *)mem;
    float *opacity = (float *)(window + WINDOW_OPACITY);
    *opacity = 1;
    static const uint32_t rgb[] = {0x0b3038, 0xff2c63, 0x43f06a, 0x101010};
    static const double place[] = {0, 0.2, 0.7, 1};
    static const float box[][4] = {{0, 0, 1280, 720}, {300, 0, 980, 1}, {299, 0, 1, 720}, {0, 0, 300, 720}, {40, 600, 220, 48},
        {500, 300, 24, 24}, {-50, 650, 400, 200}, {900, 100, 300, 500}, {1279, 719, 1, 1}};
    orig_paint_quad = phoenix;
    for (int angle = 0; angle < 360; angle += 15) {
        char line[200];
        double a = (angle + 0.03) * M_PI / 180;
        snprintf(line, sizeof line, "%.0f %.0f 0b3038@0 ff2c63@200 43f06a@700 101010@1000", sin(a) * 10000, -cos(a) * 10000);
        ngradients = 0;
        gr_read(line, 0x1f2c63ff);
        assert(ngradients == 1 && gradients[0].n == 4);
        for (size_t i = 0; i < sizeof box / sizeof *box; i++) {
            struct quad q = {.x = box[i][0], .y = box[i][1], .w = box[i][2], .h = box[i][3], .solid = gr_hsla(0x1f2c63), .round = {8, 8, 8, 8}, .widths = {1, 1, 1, 1}};
            q.border = gr_hsla(0xffffff);
            struct quad given = q;
            ngot = 0;
            paint_quad_hook(window, &given);
            assert(ngot >= 1 && ngot <= 3);
            for (int k = 0; k < ngot; k++) assert(got[k].kind == 1 && got[k].round[2] == 8 && got[k].widths[0] == (k == ngot - 1) && got[k].angle >= 0 && got[k].angle <= 360);
            for (int p = 0; p < 25; p++) {
                float x = q.x + q.w * (float)(p % 5) / 4, y = q.y + q.h * (float)(p / 5) / 4;
                double seen[3] = {1, 0, 1}, want[3], c[4];
                for (int k = 0; k < ngot; k++) {
                    shader(&got[k], x, y, c);
                    for (int j = 0; j < 3; j++) seen[j] = seen[j] * (1 - c[3]) + c[j] * c[3];
                }
                wanted(angle, rgb, place, 4, 1280, 720, x, y, want);
                for (int j = 0; j < 3; j++)
                    if (fabs(seen[j] - want[j]) > 0.008) {
                        printf("angle %d box %zu at %g %g: %g, not %g\n", angle, i, x, y, seen[j], want[j]);
                        return 1;
                    }
            }
        }
    }
    pieces(window, opacity);
    ngradients = 0;
    gr_read("0 10000 0b3038@0 ff2c63@200 43f06a@700 101010@1000", 0x1f2c63ff);
    // small boxes need one, others stay as they are
    struct quad q = {.x = 10, .y = 10, .w = 20, .h = 20, .solid = gr_hsla(0x1f2c63)};
    q.solid.a = 0.5f;
#define PAINT(q) do { struct quad given = q; ngot = 0; paint_quad_hook(window, &given); } while (0)
    PAINT(q);
    assert(ngot == 1 && got[0].c0.a == 0.5f && got[0].c1.a == 0.5f);
    q.solid = gr_hsla(0x1f2c64);
    PAINT(q);
    assert(ngot == 1 && !memcmp(&got[0], &q, sizeof q));
    q.solid = gr_hsla(0x1f2c63);
    q.solid.a = 0;   // see-through
    PAINT(q);
    assert(ngot == 1 && !got[0].kind);
    // a fade from the colour to nothing, and a ring in it: the gradient's colour there
    q.kind = 1;
    q.c0 = q.c1 = q.border = gr_hsla(0x1f2c63);
    q.c1.a = 0;
    q.widths[0] = 2;
    PAINT(q);
    struct hsla there = gr_there(&gradients[0], gr_along(&gradients[0], mem + 2, 20, 20), 1);
    assert(ngot == 1 && gr_rgb(got[0].c0) == gr_rgb(there) && gr_rgb(got[0].c1) == gr_rgb(there) && got[0].c0.a == 1 && got[0].c1.a == 0 && gr_rgb(got[0].border) == gr_rgb(there));
    // a window without a size, and lines that aren't right
    mem[2] = 0;
    q = (struct quad){.w = 20, .h = 20, .solid = gr_hsla(0x1f2c63)};
    PAINT(q);
    assert(ngot == 1 && !got[0].kind);
    ngradients = 0;
    static const char *const bad[] = {"", "0", "0 10000", "0 10000 ", "0 10000 000000@0", "5 5 000000@0 ffffff@1000", "0 10000 00000@0 ffffff@1000",
        "0 10000 000000 ffffff", "0 10000 000000@900 ffffff@100", "0 10000 000000@0 ffffff@99999"};
    for (size_t i = 0; i < sizeof bad / sizeof *bad; i++) gr_read(bad[i], 0xff);
    assert(!ngradients);
    for (int i = 0; i < 99; i++) gr_read("0 10000 000000@0 ffffff@1 000000@2 ffffff@3 000000@4 ffffff@5 000000@6 ffffff@7", 0xff);
    assert(ngradients == GRADIENTS && gradients[0].n == GRADIENT_STOPS);
    puts("ok");
    return 0;
}
"""
)


def test_gradient_native():
    for sanitizer in (None, "address"):
        out = run(BOXES, sanitizer=sanitizer)
        assert out is None or out.strip() == "ok", out
    print("gradients native ok" if out else "gradients native: no compiler, skipped")


def test_quick_css_native(tmp_path=None):
    import tempfile

    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(tmp_path or d) / "native-palette.txt"
        for sanitizer in (None, "address"):
            out = run(HARNESS + THEME + SRC + MAIN, path, sanitizer=sanitizer)
            assert out is None or out.strip() == "ok", out
    print("QuickCSS native ok" if out else "QuickCSS native: no compiler, skipped")


if __name__ == "__main__":
    test_quick_css_native()
    test_gradient_native()
