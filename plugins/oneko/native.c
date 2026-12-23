// SPDX-License-Identifier: GPL-3.0-or-later
// Oneko: a small cat runs after the mouse pointer inside Discord's window and falls asleep next to
// it. The pictures and the movement are oncord's own.

// The cat is an absolutely placed div at the start of the overlay list (overlay.h), a plain div per
// run of pixels, so popouts and menus draw over it and it takes no clicks. The mouse position is in
// the Window (ONK_MOUSE). The sign-in screen has none to read, so there it sits in a corner.

// While it runs it asks for a redraw every ONK_STEP_MS; otherwise redraw.h's tick only looks at the
// mouse.

#include "native.addr.h"
#include "../../preload/native/redraw.h"
#include "../../preload/native/overlay.h"

#define ONK_NAME "Oneko"
#define ONK_VIEW 2              // redraw.h's slot: the workspace (panel.h has 0, InAppNotices 1)

#define ONK_W 20                // a picture, in its pixels
#define ONK_H 14
#define ONK_PX 2.0f             // screen px (logical) per picture pixel
#define ONK_STEP_MS 80          // one running step
#define ONK_STRIDE 7.0f         // px per step: about 90 px a second
#define ONK_WAKE 40.0f          // how far the pointer must be before the cat gets up
#define ONK_NAP_MS 8000         // sitting this long, it sleeps
#define ONK_CORNER 24.0f        // signed out: from the window's bottom-left corner
#define ONK_FAR 20000.0f        // a position past this is not a real one

enum {
    ONK_SIT,
    ONK_SLEEP,
    ONK_RUN1,
    ONK_RUN2,
    ONK_NFRAMES
};

// o outline, w white, s shade, p pink, . nothing. Facing right, mirrored to run left.
static const char *const onk_frames[ONK_NFRAMES][ONK_H] = {
    [ONK_SIT] = {
        "....................",
        "....o.......o.......",
        "...opo.....opo......",
        "...owwooooowwo......",
        "...owwwwwwwwwo......",
        "...owowwwwwowo......",
        "...owwwwpwwwwo......",
        "....owwwwwwwo.......",
        "....owwwwwwwo.......",
        "...owwwwwwwwwo......",
        "...owwwwwwwwwo..o...",
        "...owwwwwwwwwo.owo..",
        "...owwowwwowwoowo...",
        "....oooooooooooo....",
    },
    [ONK_SLEEP] = {
        "....................",
        "....................",
        "....................",
        "....................",
        "....................",
        "....o.......o.......",
        "...opo.....opo......",
        "...owwooooowwoooo...",
        "...owwwwwwwwwwwwwo..",
        "...owoowwwoowwwwwo..",
        "...owwwwpwwwwwwwwo..",
        "...owwwwwwwwwwwwso..",
        "....osssssssssssso..",
        ".....oooooooooooo...",
    },
    [ONK_RUN1] = {
        "....................",
        "...........o.....o..",
        "..........opooooopo.",
        ".oo.......owwwwwwwo.",
        "owwo.....owwwwwwwwwo",
        "owo.oooooowwwowwwowo",
        "owoowwwwwwwwwwwpwwwo",
        "owowwwwwwwwwwwwwwwwo",
        "owwwwwwwwwwwwwwwwwo.",
        ".oowwwwwwwwwwooooo..",
        "...owwwwwwwwo.......",
        "...owoooooowo.......",
        "..owwo....owwo......",
        "...oo......oo.......",
    },
    [ONK_RUN2] = {
        "....................",
        "...........o.....o..",
        "...oo.....opooooopo.",
        "..owwo....owwwwwwwo.",
        "..owo.oooowwwwwwwwwo",
        "..owoowwwwwwwowwwowo",
        "..owowwwwwwwwwwpwwwo",
        "..owwwwwwwwwwwwwwwwo",
        "...oowwwwwwwwwwwwwo.",
        "....owwwwwwwwooooo..",
        ".....owwwwwwo.......",
        "......owoowo........",
        "......owoowo........",
        ".......o..o.........",
    },
};

struct onk_hsla {
    float h, s, l, a;
};
static const char onk_keys[] = "owsp";
static __attribute__((unused)) const struct onk_hsla onk_palette[] = {
    {0.6667f, 0.0492f, 0.2392f, 1.0f},   // o  #3a3a40
    {0.0000f, 0.0000f, 0.9569f, 1.0f},   // w  #f4f4f4
    {0.6667f, 0.0753f, 0.8176f, 1.0f},   // s  #cdcdd4
    {0.9762f, 0.6140f, 0.7765f, 1.0f},   // p  #e9a3ad
};

struct onk_cat {
    float x, y;            // its top-left corner, window px
    int frame, left;       // what it shows, and mirrored (running left)
    int running, placed;   // placed: it has a position at all
    long long still;       // since when it has sat still
};
static __attribute__((unused)) struct onk_cat onk;

// Where the cat sits for a pointer at (mx, my): just left of it, its feet a little under it
static __attribute__((unused)) void onk_spot(float mx, float my, float *tx, float *ty) {
    *tx = mx - ONK_W * ONK_PX - 4.0f;
    *ty = my - ONK_H * ONK_PX + 8.0f;
}

// oncord.dll doesn't link libm. Newton's method is exact enough for pixels.
static __attribute__((unused)) float onk_sqrt(float v) {
    if (!(v > 0)) return 0;
    float r = v > 1 ? v : 1;
    for (int i = 0; i < 24; i++) r = 0.5f * (r + v / r);
    return r;
}

// Moves the cat one step towards a pointer at (mx, my). 1 when a redraw is due.
static __attribute__((unused)) int onk_step(struct onk_cat *c, float mx, float my, long long now) {
    float tx, ty;
    onk_spot(mx, my, &tx, &ty);
    if (!c->placed) {   // the first time: there already
        c->x = tx, c->y = ty, c->frame = ONK_SIT, c->left = 0, c->running = 0, c->placed = 1, c->still = now;
        return 1;
    }
    float dx = tx - c->x, dy = ty - c->y;
    float d2 = dx * dx + dy * dy;
    if (!c->running) {
        if (d2 > ONK_WAKE * ONK_WAKE) c->running = 1;
        else if (c->frame == ONK_SIT && now - c->still >= ONK_NAP_MS) {
            c->frame = ONK_SLEEP;
            return 1;
        } else return 0;
    }
    if (d2 <= ONK_STRIDE * ONK_STRIDE) {   // there: sit
        c->x = tx, c->y = ty, c->frame = ONK_SIT, c->running = 0, c->still = now;
        return 1;
    }
    float d = onk_sqrt(d2);
    c->x += dx / d * ONK_STRIDE;
    c->y += dy / d * ONK_STRIDE;
    if (dx < -0.5f) c->left = 1;
    else if (dx > 0.5f) c->left = 0;
    c->frame = c->frame == ONK_RUN1 ? ONK_RUN2 : ONK_RUN1;
    return 1;
}

// Calls put(x, y, len, colour index) for each run of one colour in a picture, mirrored if left.
// Returns the number of runs.
typedef void (*onk_put_fn)(void *ctx, int x, int y, int len, int colour);
static __attribute__((unused)) int onk_runs(int frame, int left, onk_put_fn put, void *ctx) {
    int n = 0;
    for (int y = 0; y < ONK_H; y++) {
        const char *row = onk_frames[frame][y];
        for (int x = 0; x < ONK_W;) {
            const char *k = row[x] == '.' ? NULL : strchr(onk_keys, row[x]);
            int len = 1;
            while (x + len < ONK_W && row[x + len] == row[x]) len++;
            if (k && *k) {
                put(ctx, left ? ONK_W - x - len : x, y, len, (int)(k - onk_keys));
                n++;
            }
            x += len;
        }
    }
    return n;
}

#if NATIVE_LINUX || NATIVE_WINDOWS || NATIVE_MAC
// StyleRefinement's fields (STYLE_DEBUG). Option<Length> etc. are a u32 tag and an f32; Some(px) is
// tag 0.
#define ONK_DIV_INTER 0x8          // Div: the boxed Interactivity
#define ONK_INTER_STYLE 0x448      // its boxed base StyleRefinement
#define ONK_DIV_CHILDREN 0x40
#define ONK_S_POSITION 0x275       // u8: 1 absolute
#define ONK_S_INSET 0x1c8          // top, right, bottom, left
#define ONK_S_SIZE 0x1e8           // width, height
#define ONK_S_BACKGROUND 0x150     // Option<Fill>: tag 0 (Solid), the Hsla at +8, 0x48 bytes

static void onk_px(uint8_t *s, int field, float v) {
    uint32_t tag = 0;
    memcpy(s + field, &tag, 4);
    memcpy(s + field + 4, &v, 4);
}

// Absolute, at (x, y) from its parent's top-left (from_bottom: bottom-left), w x h, and a colour or
// none
static void onk_place(uint8_t *s, float x, float y, float w, float h, int from_bottom, const struct onk_hsla *bg) {
    s[ONK_S_POSITION] = 1;
    onk_px(s, ONK_S_INSET + (from_bottom ? 16 : 0), y);
    onk_px(s, ONK_S_INSET + 24, x);
    onk_px(s, ONK_S_SIZE, w);
    onk_px(s, ONK_S_SIZE + 8, h);
    if (bg) {
        memset(s + ONK_S_BACKGROUND, 0, 0x48);
        memcpy(s + ONK_S_BACKGROUND + 8, bg, sizeof *bg);
    }
}

static const struct native_build *onk_b;
typedef void *(*onk_div_new_fn)(void *out, const void *location);
typedef void *(*onk_into_any_fn)(void *out, void *from);
typedef void (*onk_push_fn)(void *children, void *any);
typedef void *(*onk_alloc_fn)(size_t size, size_t align);
typedef void (*onk_dealloc_fn)(void *p, size_t size, size_t align);
typedef uint8_t onk_buf[0x400] __attribute__((aligned(16)));   // more than a Div

static uint8_t *onk_div(uint8_t *out) {
    CALL_OUT((onk_div_new_fn)NATIVE_AT(onk_b, ONK_DIV_NEW), out, (void *)(base + B->div_location));
    uint8_t *inter = *(uint8_t **)(out + ONK_DIV_INTER);
    return inter ? *(uint8_t **)(inter + ONK_INTER_STYLE) : NULL;
}

static void onk_any(uint8_t any[32], uint8_t *div) {
    CALL_OUT((onk_into_any_fn)NATIVE_AT(onk_b, ONK_DIV_INTO_ANY), any, div);
}

static void onk_put_div(void *ctx, int x, int y, int len, int colour) {
    static onk_buf run;
    uint8_t *s = onk_div(run);
    if (!s) return;
    onk_place(s, x * ONK_PX, y * ONK_PX, len * ONK_PX, ONK_PX, 0, &onk_palette[colour]);
    uint8_t any[32] __attribute__((aligned(16)));
    onk_any(any, run);
    ((onk_push_fn)NATIVE_AT(onk_b, ONK_CHILDREN_PUSH))((uint8_t *)ctx + ONK_DIV_CHILDREN, any);
}

// Adds an element at the Vec's start, growing it the way Rust would.
static int onk_vec_front(struct ov_vec *v, const void *any) {
    if (v->len > v->cap || v->cap > 1 << 16 || (v->cap && !v->ptr)) return 0;   // not a Vec we know
    if (v->len == v->cap) {
        size_t cap = v->cap ? v->cap * 2 : 4;
        uint8_t *p = ((onk_alloc_fn)NATIVE_AT(onk_b, ONK_RUST_ALLOC))(cap * 32, 8);
        if (!p) return 0;
        if (v->len) memcpy(p + 32, v->ptr, v->len * 32);
        if (v->cap) ((onk_dealloc_fn)NATIVE_AT(onk_b, ONK_RUST_DEALLOC))(v->ptr, v->cap * 32, 8);
        v->ptr = p;
        v->cap = cap;
    } else {
        memmove(v->ptr + 32, v->ptr, v->len * 32);
    }
    memcpy(v->ptr, any, 32);
    v->len++;
    return 1;
}

static const uint8_t *onk_window;   // the main window, from the last overlay list
static long long onk_last_drawn;    // a cat was put in a list (0: none since off)
static int onk_stepping;            // a step is due (rd_after)
static int onk_redraws;             // asked for, since the last log line
static long long onk_log_at;

static int onk_on(void) { return native_on(ONK_NAME); }

// The pointer's position; 0 if there is no real one.
static int onk_mouse(float *mx, float *my) {
    float p[2];
    if (!onk_window || !mem_read(p, onk_window + ONK_MOUSE_POS, sizeof p)) return 0;
    if (!(p[0] > -ONK_FAR && p[0] < ONK_FAR && p[1] > -ONK_FAR && p[1] < ONK_FAR)) return 0;   // NaN too
    *mx = p[0], *my = p[1];
    return 1;
}

static void onk_redraw(void) {
    rd_redraw(ONK_VIEW);
    onk_redraws++;
    long long now = oncord_now_ms();
    if (now - onk_log_at >= 10000) {
        LOG("Oneko: %d redraws asked for in the last %lld ms\n", onk_redraws, onk_log_at ? now - onk_log_at : 0);
        onk_redraws = 0;
        onk_log_at = now;
    }
}

static void onk_tick(void);
// A running step, ONK_STEP_MS after the last one.
static void onk_run_step(void) {
    onk_stepping = 0;
    float mx, my;
    if (!onk_on() || !onk_mouse(&mx, &my)) return;
    if (onk_step(&onk, mx, my, oncord_now_ms())) onk_redraw();
    if (onk.running && !rd_after(ONK_STEP_MS, onk_run_step)) onk_stepping = 1;
}

// redraw.h's tick: takes the cat away when switched off, else sees if it should run or fall asleep
static void onk_tick(void) {
    if (!onk_on()) {
        if (onk_last_drawn) {
            onk_last_drawn = 0;
            onk.placed = 0;
            onk_redraw();
        }
        return;
    }
    float mx, my;
    if (onk_stepping || !onk_mouse(&mx, &my)) return;
    if (onk_step(&onk, mx, my, oncord_now_ms())) onk_redraw();
    if (onk.running && !rd_after(ONK_STEP_MS, onk_run_step)) onk_stepping = 1;
}

// overlay.h's callback, once the main window's overlays are built.
static void onk_list_cb(struct ov_vec *v, void *window, void **cx) {
    if (!onk_on()) return;
    rd_start();
    if (cx) rd_view(ONK_VIEW, cx);
    onk_window = window;
    float mx, my;
    if (!onk.placed && onk_mouse(&mx, &my)) onk_step(&onk, mx, my, oncord_now_ms());
    if (!onk.placed) return;
    static onk_buf cat;
    uint8_t *s = onk_div(cat);
    if (!s) return;
    onk_place(s, onk.x, onk.y, ONK_W * ONK_PX, ONK_H * ONK_PX, 0, NULL);
    onk_runs(onk.frame, onk.left, onk_put_div, cat);
    uint8_t any[32] __attribute__((aligned(16)));
    onk_any(any, cat);
    if (onk_vec_front(v, any)) onk_last_drawn = oncord_now_ms();
}

// The sign-in page's root gets the cat as its last node, and changes only when Phoenix draws that
// page.
static long long onk_auth_since;
static void onk_put_node(void *ctx, int x, int y, int len, int colour) {
    void **cat = ctx;
    void *run = ((node0_fn)at(NODE_NEW))();
    onk_place(((uint8_t *(*)(void **))NATIVE_AT(onk_b, ONK_NODE_STYLE))(&run), x * ONK_PX, y * ONK_PX,
        len * ONK_PX, ONK_PX, 0, &onk_palette[colour]);
    *cat = ((node2_fn)at(NODE_ADD))(*cat, run);
}
static void *onk_auth_cb(void *root, void *theme) {
    (void)theme;
    if (!onk_on()) {
        onk_auth_since = 0;
        return root;
    }
    long long now = oncord_now_ms();
    if (!onk_auth_since) onk_auth_since = now;
    void *cat = ((node0_fn)at(NODE_NEW))();
    onk_place(((uint8_t *(*)(void **))NATIVE_AT(onk_b, ONK_NODE_STYLE))(&cat), ONK_CORNER, ONK_CORNER,
        ONK_W * ONK_PX, ONK_H * ONK_PX, 1, NULL);
    onk_runs(now - onk_auth_since >= ONK_NAP_MS ? ONK_SLEEP : ONK_SIT, 0, onk_put_node, &cat);
    return ((node2_fn)at(NODE_ADD))(root, cat);
}

static void onk_install(const struct native_build *b) {
    onk_b = b;
    if (b->fn[ONK_APP_NOTIFY].addr) rd_set_notify(NATIVE_AT(b, ONK_APP_NOTIFY));
#if NATIVE_LINUX
    if (b->fn[ONK_WAIT].addr) rd_set_wait(b, ONK_WAIT);
#endif
    rd_on_tick(onk_tick);
    if (ov_on_list(b, ONK_OVERLAYS, onk_list_cb)) {
        fprintf(stderr, "[oncord] Oneko: couldn't hook the overlays, off\n");
        return;
    }
    static const int need[] = {NODE_NEW, NODE_ADD};
    int nodes = b->fn[ONK_AUTH_PAGE].addr && b->fn[ONK_NODE_STYLE].addr;
    for (size_t i = 0; nodes && i < sizeof need / sizeof *need; i++) nodes = fits(B, need[i]);
    int auth = nodes && !ov_on_auth(b, ONK_AUTH_PAGE, onk_auth_cb);
    LOG("Oneko: in the overlays%s\n", auth ? " and on the sign-in screen" : "");
}

#else   // Intel Macs and no OS: nothing native runs
static void onk_install(const struct native_build *b) { (void)b; }
#endif

NATIVE_PLUGIN(oneko, "Oneko", ONK_BUILDS, ONK_NFN, ONK_NDATA, onk_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&oneko)
