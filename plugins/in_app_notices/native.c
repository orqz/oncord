// SPDX-License-Identifier: GPL-3.0-or-later
// InAppNotices: oncord's notices as banners in the bottom-right corner of Discord's window. The
// proxy appends "title<TAB>body" lines to native-notices.txt; those from before the start don't
// count.

// Signed in, the banners go at the end of the workspace's overlay list (OVERLAYS), over everything;
// signed out, on the sign-in screen (AUTH_PAGE). They're plain divs, so they take no clicks. While
// one counts down the workspace is notified each frame. A tick on the UI thread finds a notice that
// arrives while nothing moves.

// native-notices-active gets this Phoenix's pid the first time either hook runs, 0 if we gave up:
// the proxy then uses system notifications.

#include "native.addr.h"
#include "../../preload/native/redraw.h"
#include "../../preload/native/text_colour.h"
#include "../../preload/native/overlay.h"   // the overlay and sign-in hooks, shared with Oneko
#define IAN_VIEW 1   // redraw.h's slot: the workspace whose overlays we draw on (panel.h has 0)

#define IAN_NAME "InAppNotices"
#define IAN_DURATION_MS 5000
#define IAN_SHOWN 3          // the newest at once; the others wait
#define IAN_KEEP 16          // kept, shown or waiting; past it the oldest go
#define IAN_WIDTH 360.0f
#define IAN_MARGIN 16.0f
#define IAN_TITLE_STYLE 3    // Mana text style: a switch label's (semibold)
#define IAN_BODY_STYLE 15    // Mana text style: a description's

// Div: the boxed Interactivity at +8, its StyleRefinement at +0x448 (DIV_FLEX's code), children at
// +0x40. StyleRefinement, from its Debug (STYLE_DEBUG):
#define IAN_DIV_INTER 0x8
#define IAN_INTER_STYLE 0x448
#define IAN_DIV_CHILDREN 0x40
#define IAN_S_DISPLAY 0x277        // u8: 1 flex
#define IAN_S_POSITION 0x275       // u8: 1 absolute
#define IAN_S_DIRECTION 0x278      // u8: 1 column
#define IAN_S_INSET 0x1c8          // 4 x Option<Length>: top, right, bottom, left
#define IAN_S_SIZE 0x1e8           // width, height
#define IAN_S_PADDING 0x198        // top, right, bottom, left
#define IAN_S_GAP 0x1b8            // 2 x Option<DefiniteLength>
#define IAN_S_BORDER 0x110         // 4 x Option<AbsoluteLength>
#define IAN_S_RADII 0x130          // 4 x Option<AbsoluteLength>
#define IAN_S_BACKGROUND 0x150     // Option<Fill>, 0x48 bytes
#define IAN_S_BORDER_COLOR 0x250   // Option<Hsla>
#define IAN_STYLE_BYTES 0x280      // StyleRefinement's size (TEXT_NEW copies one)
// Option<Length> etc.: a u32 tag and an f32 (Sunbird's encodings)
#define IAN_PX(v) ((uint64_t)ian_bits(v) << 32)
#define IAN_FRACTION(v) (((uint64_t)ian_bits(v) << 32) | 2)

static const struct native_build *ian_b;
static char ian_path[512], ian_active_path[512];
static long long ian_offset = -1;   // native-notices.txt: what was read of it
static long long ian_next_poll;

struct ian_notice {
    const char *title, *body;
    long long since;
};   // since: first drawn (0: waiting)
static struct ian_notice ian_q[IAN_KEEP];
static int ian_n;

static uint32_t ian_bits(float f) {
    uint32_t u;
    memcpy(&u, &f, 4);
    return u;
}

// ---------------------------------------------------------------- the file

static void ian_add(const char *line, size_t n) {
    const char *tab = strchr(line, '\t');   // (line ends in a \n and a NUL)
    if (tab && tab >= line + n) tab = NULL;
    size_t tn = tab ? (size_t)(tab - line) : n;
    // interned: Phoenix may keep a text it drew (its layout caches)
    const char *title = intern(line, tn).p, *body = intern(tab ? tab + 1 : "", tab ? n - tn - 1 : 0).p;
    if (ian_n == IAN_KEEP) {   // full: the oldest goes
        memmove(ian_q, ian_q + 1, sizeof *ian_q * (IAN_KEEP - 1));
        ian_n--;
    }
    ian_q[ian_n++] = (struct ian_notice){title, body, 0};
    LOG("InAppNotices: %s\n", title);
}

// Read what was appended since last time. 1: a notice came.
static int ian_poll(void) {
    struct stat st;
    if (stat(ian_path, &st) != 0) {
        ian_offset = 0;
        return 0;
    }
    if (ian_offset < 0) {
        ian_offset = st.st_size;
        return 0;
    }   // what was there before Phoenix started
    if (st.st_size == ian_offset) return 0;
    if (st.st_size < ian_offset) ian_offset = 0;                 // the proxy started it again
    FILE *f = fopen(ian_path, "r");
    if (!f) return 0;
    char *line = NULL;
    size_t cap = 0;
    long long at = 0;
    ssize_t n;
    int added = 0;
    while ((n = getline(&line, &cap, f)) > 0) {
        if (line[n - 1] != '\n') break;            // half written: next time
        long long start = at;
        at += n;
        if (start < ian_offset) continue;
        size_t len = (size_t)n - 1;
        if (len && line[len - 1] == '\r') len--;
        if (len) {
            ian_add(line, len);
            added = 1;
        }
    }
    free(line);
    fclose(f);
    if (at > ian_offset) ian_offset = at;
    return added;
}

static int ian_on(void) { return native_on(IAN_NAME); }

// native-notices-active: this Phoenix's pid while it draws notices, 0 once it can't
static int ian_gave_up;
static void ian_say_active(int pid) {
    FILE *f = fopen(ian_active_path, "w");
    if (f) {
        fprintf(f, "%d\n", pid);
        fclose(f);
    }
}

// Drop banners whose time ran out. 1: at least one went.
static int ian_expire(long long now) {
    int gone = 0;
    for (int i = 0; i < ian_n;)
        if (ian_q[i].since && now - ian_q[i].since >= IAN_DURATION_MS) {
            memmove(ian_q + i, ian_q + i + 1, sizeof *ian_q * (size_t)(ian_n - i - 1));
            ian_n--;
            gone = 1;
        } else i++;
    return gone;
}

#if NATIVE_WINDOWS
// The UI thread's timer: notices show and go even when Phoenix draws nothing by itself
static void __attribute__((ms_abi)) ian_tick(HWND_ h, uint32_t msg, uintptr_t id, uint32_t ms) {
    (void)h;
    (void)msg;
    (void)id;
    (void)ms;
    int on = ian_on();
    int changed = ian_poll() && on;
    changed |= ian_expire(oncord_now_ms());
    if (!on && ian_n) {
        ian_n = 0;
        changed = 1;
    }
    if (changed) EnumThreadWindows(GetCurrentThreadId(), palette_redraw_window, 0);
}
#endif

// ---------------------------------------------------------------- colours

struct ian_hsla {
    float h, s, l, a;
};

static struct ian_hsla ian_hsla(uint32_t rgba) {   // 0xRRGGBBAA, as the theme has them
    float r = (rgba >> 24 & 255) / 255.0f, g = (rgba >> 16 & 255) / 255.0f, b = (rgba >> 8 & 255) / 255.0f;
    float mx = r > g ? (r > b ? r : b) : (g > b ? g : b), mn = r < g ? (r < b ? r : b) : (g < b ? g : b);
    struct ian_hsla c = {0, 0, (mx + mn) / 2, (rgba & 255) / 255.0f};
    float d = mx - mn;
    if (d > 0) {
        c.s = c.l > 0.5f ? d / (2 - mx - mn) : d / (mx + mn);
        float h = mx == r ? (g - b) / d + (g < b ? 6 : 0) : mx == g ? (b - r) / d + 2
                                                                    : (r - g) / d + 4;
        c.h = h / 6;
    }
    return c;
}

enum {
    IAN_BG,
    IAN_EDGE,
    IAN_TITLE,
    IAN_BODY,
    IAN_ACCENT,
    IAN_NCOLOURS
};
static const char *const ian_token_names[IAN_NCOLOURS] = {
    "background-base-lowest",
    "border-subtle",
    "text-strong",
    "text-muted",
    "background-brand",
};
static const uint32_t ian_fallback[IAN_NCOLOURS] = {
    // Discord's dark theme
    0x121214ff,
    0x2e2e34ff,
    0xfbfbfbff,
    0xa0a0aaff,
    0x5865f2ff,
};
static long ian_tokens[IAN_NCOLOURS];

static void ian_find_tokens(void) {
    for (int k = 0; k < IAN_NCOLOURS; k++) ian_tokens[k] = -1;
    if (!B->token_names || !B->ntokens) return;
    // only if the names are the ones this build should have (as QuickCSS checks)
    const struct str *names = (const struct str *)(base + B->token_names);
    uint64_t h = 0xcbf29ce484222325ull;
    for (uint32_t i = 0; i < B->ntokens; i++) {
        if (names[i].n > 128) return;
        for (size_t k = 0; k <= names[i].n; k++)
            h = (h ^ (k < names[i].n ? (uint8_t)names[i].p[k] : '\n')) * 0x100000001b3ull;
    }
    if (h != B->tokens_fnv) return;
    for (int k = 0; k < IAN_NCOLOURS; k++)
        for (uint32_t i = 0; i < B->ntokens; i++)
            if (names[i].n == strlen(ian_token_names[k]) && !memcmp(names[i].p, ian_token_names[k], names[i].n))
                ian_tokens[k] = i;
}

// The colours as 0xRRGGBBAA, from a theme state (what THEME returns) or the fixed ones.
static void ian_rgba(const uint8_t *theme, uint32_t *out) {
    const uint32_t *t = theme ? theme_colours(theme + THEME_COLOURS) : NULL;
    for (int k = 0; k < IAN_NCOLOURS; k++)
        out[k] = t && ian_tokens[k] >= 0 ? t[ian_tokens[k]] : ian_fallback[k];
}

static void ian_colours(void **cx, uint32_t *rgba, struct ian_hsla *out) {
    uint8_t *theme = NULL;
    if (ian_b->fn[IAN_THEME].addr && cx && *cx)   // THEME takes the app (cx's first word)
        theme = ((uint8_t *(*)(void *))NATIVE_AT(ian_b, IAN_THEME))(*cx);
    ian_rgba(theme, rgba);
    for (int k = 0; k < IAN_NCOLOURS; k++) out[k] = ian_hsla(rgba[k]);
}

// ---------------------------------------------------------------- building

typedef uint8_t ian_buf[0x400] __attribute__((aligned(16)));   // bigger than a Div (0x88) or a Text (0x328)
typedef void *(*ian_div_new_fn)(void *out, const void *location);
typedef void *(*ian_into_any_fn)(void *out, void *from);
typedef void (*ian_push_fn)(void *children, void *any);
typedef void *(*ian_text_new_fn)(void *out, uint32_t style, void *text, const void *location);
typedef void *(*ian_alloc_fn)(size_t size, size_t align);
typedef void (*ian_dealloc_fn)(void *p, size_t size, size_t align);
typedef void (*ian_notify_fn)(void *app, uint32_t lo, uint32_t hi);

static void ian_put(uint8_t *at, const void *v, size_t n) { memcpy(at, v, n); }
static void ian_len(uint8_t *s, int field, uint64_t v) { ian_put(s + field, &v, 8); }
static void ian_u8(uint8_t *s, int field, uint8_t v) { s[field] = v; }
static void ian_colour(uint8_t *s, int field, struct ian_hsla c) {   // Some(Hsla): a u32 tag, four f32
    uint32_t one = 1;
    ian_put(s + field, &one, 4);
    ian_put(s + field + 4, &c, 16);
}
static void ian_background(uint8_t *s, struct ian_hsla c) {   // Some(Fill::Solid): tag 0, the colour at +8
    memset(s + IAN_S_BACKGROUND, 0, 0x48);
    ian_put(s + IAN_S_BACKGROUND + 8, &c, 16);
}

static uint8_t *ian_style(uint8_t *div) {
    uint8_t *inter = *(uint8_t **)(div + IAN_DIV_INTER);
    return inter ? *(uint8_t **)(inter + IAN_INTER_STYLE) : NULL;
}

static uint8_t *ian_div(uint8_t *out) {
    CALL_OUT((ian_div_new_fn)NATIVE_AT(ian_b, IAN_DIV_NEW), out, (void *)(base + B->div_location));
    return ian_style(out);
}

static void ian_push(uint8_t *div, void *any) {
    ((ian_push_fn)NATIVE_AT(ian_b, IAN_CHILDREN_PUSH))(div + IAN_DIV_CHILDREN, any);
}

static void ian_push_div(uint8_t *parent, uint8_t *child) {
    uint8_t any[32] __attribute__((aligned(16)));
    CALL_OUT((ian_into_any_fn)NATIVE_AT(ian_b, IAN_DIV_INTO_ANY), any, child);
    ian_push(parent, any);
}

// One of Mana's texts, in one of Discord's text styles and our colour.
static void ian_push_text(uint8_t *parent, const char *s, uint32_t style, uint32_t rgba) {
    static ian_buf t;
    uint8_t text[24] __attribute__((aligned(8)));   // SharedString: a &'static str (tag 24)
    size_t n = strlen(s);
    memset(text, 0, sizeof text);
    text[0] = 24;
    memcpy(text + 8, &s, 8);
    memcpy(text + 16, &n, 8);
    memset(t, 0, sizeof t);
    CALL_OUT((ian_text_new_fn)NATIVE_AT(ian_b, IAN_TEXT_NEW), t, style, text, (void *)(base + B->div_location));
    text_colour(t, rgba);
    uint8_t any[32] __attribute__((aligned(16)));
    CALL_OUT((ian_into_any_fn)NATIVE_AT(ian_b, IAN_TEXT_INTO_ANY), any, t);
    ian_push(parent, any);
}

// The looks, written into a StyleRefinement: a Div's or a node's, the fields are the same
static void ian_style_stack(uint8_t *s) {   // bottom right, the banners top to bottom
    ian_u8(s, IAN_S_POSITION, 1);
    ian_len(s, IAN_S_INSET + 8, IAN_PX(IAN_MARGIN));    // right
    ian_len(s, IAN_S_INSET + 16, IAN_PX(IAN_MARGIN));   // bottom
    ian_len(s, IAN_S_SIZE, IAN_PX(IAN_WIDTH));
    ian_u8(s, IAN_S_DISPLAY, 1);
    ian_u8(s, IAN_S_DIRECTION, 1);
    for (int k = 0; k < 2; k++) ian_len(s, IAN_S_GAP + 8 * k, IAN_PX(8));
}

static void ian_style_card(uint8_t *s, const struct ian_hsla *c) {
    ian_u8(s, IAN_S_DISPLAY, 1);
    ian_u8(s, IAN_S_DIRECTION, 1);
    for (int k = 0; k < 2; k++) ian_len(s, IAN_S_GAP + 8 * k, IAN_PX(4));
    ian_len(s, IAN_S_PADDING + 0, IAN_PX(12));
    ian_len(s, IAN_S_PADDING + 8, IAN_PX(16));
    ian_len(s, IAN_S_PADDING + 16, IAN_PX(12));
    ian_len(s, IAN_S_PADDING + 24, IAN_PX(16));
    for (int k = 0; k < 4; k++) {
        ian_len(s, IAN_S_RADII + 8 * k, IAN_PX(8));
        ian_len(s, IAN_S_BORDER + 8 * k, IAN_PX(1));
    }
    ian_colour(s, IAN_S_BORDER_COLOR, c[IAN_EDGE]);
    ian_background(s, c[IAN_BG]);
}

static void ian_style_bar(uint8_t *s, float left, const struct ian_hsla *c) {   // what is left of its time
    ian_len(s, IAN_S_SIZE, IAN_FRACTION(left));
    ian_len(s, IAN_S_SIZE + 8, IAN_PX(3));
    for (int k = 0; k < 4; k++) ian_len(s, IAN_S_RADII + 8 * k, IAN_PX(2));
    ian_background(s, c[IAN_ACCENT]);
}

static int ian_card(uint8_t *out, const struct ian_notice *q, float left, const uint32_t *rgba, const struct ian_hsla *c) {
    uint8_t *s = ian_div(out);
    if (!s) return 0;
    ian_style_card(s, c);
    ian_push_text(out, q->title, IAN_TITLE_STYLE, rgba[IAN_TITLE]);
    if (*q->body) ian_push_text(out, q->body, IAN_BODY_STYLE, rgba[IAN_BODY]);
    static ian_buf bar;
    uint8_t *b = ian_div(bar);
    if (b) {
        ian_style_bar(b, left, c);
        ian_push_div(out, bar);
    }
    return 1;
}

// Which banners show now (the newest IAN_SHOWN), each started when first drawn, and how much of its
// time is left. Returns the first index shown, or -1.
static int ian_frame(long long now) {
    if (now >= ian_next_poll) {
        ian_next_poll = now + 250;
        ian_poll();
    }
    if (!ian_on()) {
        ian_n = 0;
        return -1;
    }
    ian_expire(now);
    if (!ian_n) return -1;
    int first = ian_n > IAN_SHOWN ? ian_n - IAN_SHOWN : 0;
    for (int i = first; i < ian_n; i++)
        if (!ian_q[i].since) ian_q[i].since = now;
    return first;
}

static float ian_left(const struct ian_notice *q, long long now) {
    float left = 1.0f - (float)(now - q->since) / IAN_DURATION_MS;
    return left < 0 ? 0 : left;
}

// One more at the end of a Vec<AnyElement>, grown the way Rust does, as Rust frees it later with
// the same size and alignment
static int ian_vec_push(struct ov_vec *v, const void *any) {
    if (v->len > v->cap || v->cap > 1 << 16 || (v->cap && !v->ptr)) return 0;   // not a Vec we know
    if (v->len == v->cap) {
        size_t cap = v->cap ? v->cap * 2 : 4;
        uint8_t *p = ((ian_alloc_fn)NATIVE_AT(ian_b, IAN_RUST_ALLOC))(cap * 32, 8);
        if (!p) return 0;
        if (v->len) memcpy(p, v->ptr, v->len * 32);
        if (v->cap) ((ian_dealloc_fn)NATIVE_AT(ian_b, IAN_RUST_DEALLOC))(v->ptr, v->cap * 32, 8);
        v->ptr = p;
        v->cap = cap;
    }
    memcpy(v->ptr + v->len * 32, any, 32);
    v->len++;
    return 1;
}

// The banners, after Phoenix's own overlays.
static void ian_draw(struct ov_vec *v, void **cx) {
    long long now = oncord_now_ms();
    int first = ian_frame(now);
    if (first < 0) return;
    uint32_t rgba[IAN_NCOLOURS];
    struct ian_hsla c[IAN_NCOLOURS];
    ian_colours(cx, rgba, c);
    static ian_buf stack, card;
    uint8_t *s = ian_div(stack);
    if (!s) return;
    ian_style_stack(s);
    for (int i = first; i < ian_n; i++)   // the newest at the bottom, nearest the corner
        if (ian_card(card, &ian_q[i], ian_left(&ian_q[i], now), rgba, c)) ian_push_div(stack, card);
    uint8_t any[32] __attribute__((aligned(16)));
    CALL_OUT((ian_into_any_fn)NATIVE_AT(ian_b, IAN_DIV_INTO_ANY), any, stack);
    if (!ian_vec_push(v, any)) {   // (leaks the element, never seen)
        LOG("InAppNotices: the overlay list isn't a Vec we know, giving up\n");
        ian_gave_up = 1;
        ian_say_active(0);   // the proxy goes back to system notifications
        return;
    }
    // another frame soon, for the bar and to go on time (cx is the workspace's Context)
    if (ian_b->fn[IAN_APP_NOTIFY].addr && cx && *cx)
        ((ian_notify_fn)NATIVE_AT(ian_b, IAN_APP_NOTIFY))(*cx, ((uint32_t *)cx)[2], ((uint32_t *)cx)[3]);
}

// ---------------------------------------------------------------- the sign-in screen

// A node view, as oncord's page is: its builder (AUTH_PAGE) returns the root node, and the banners
// go in as its last child. Its first argument is the theme state, as THEME returns it. The view
// redraws by itself, for its text cursor.

typedef uint8_t *(*ian_node_style_fn)(void **node);
static int ian_nodes;   // the node functions are all there (checked at install)

static uint8_t *ian_nstyle(void **node) {
    return ((ian_node_style_fn)NATIVE_AT(ian_b, IAN_NODE_STYLE))(node);
}

static void *ian_ntext(const char *s, uint16_t style, uint32_t rgba) {
    buf t;
    text(t, s);
#if NATIVE_MAC   // not in oncord's Mac build table: InAppNotices' own (native.addr.h)
    void *n = ((text_style_fn)NATIVE_AT(ian_b, IAN_NTEXT_STYLE))(((node0_fn)at(NODE_NEW))(), style);
    n = ((text_color_fn)NATIVE_AT(ian_b, IAN_NTEXT_COLOR))(n, rgba);
    return ((text_set_fn)NATIVE_AT(ian_b, IAN_NTEXT_SET))(n, t);
#else
    void *n = ((text_style_fn)at(TEXT_STYLE))(((node0_fn)at(NODE_NEW))(), style);
    n = ((text_color_fn)at(TEXT_COLOR))(n, rgba);
    return ((text_set_fn)at(TEXT_SET))(n, t);
#endif
}

static void *ian_nbanners(const uint8_t *theme) {
    long long now = oncord_now_ms();
    int first = ian_frame(now);
    if (first < 0) return NULL;
    uint32_t rgba[IAN_NCOLOURS];
    struct ian_hsla c[IAN_NCOLOURS];
    ian_rgba(theme, rgba);
    for (int k = 0; k < IAN_NCOLOURS; k++) c[k] = ian_hsla(rgba[k]);
    node0_fn nnew = (node0_fn)at(NODE_NEW);
    node2_fn add = (node2_fn)at(NODE_ADD);
    void *stack = nnew();
    ian_style_stack(ian_nstyle(&stack));
    for (int i = first; i < ian_n; i++) {
        void *card = nnew();
        ian_style_card(ian_nstyle(&card), c);
        card = add(card, ian_ntext(ian_q[i].title, IAN_TITLE_STYLE, rgba[IAN_TITLE]));
        if (*ian_q[i].body) card = add(card, ian_ntext(ian_q[i].body, IAN_BODY_STYLE, rgba[IAN_BODY]));
        void *bar = nnew();
        ian_style_bar(ian_nstyle(&bar), ian_left(&ian_q[i], now), c);
        stack = add(stack, add(card, bar));
    }
    return stack;
}

static void ian_started(void);
static void *ian_auth_cb(void *root, void *theme) {   // after the sign-in page is built (overlay.h)
    ian_started();
    void *stack = ian_nbanners(theme);
    return stack ? ((node2_fn)at(NODE_ADD))(root, stack) : root;
}

// ---------------------------------------------------------------- the hooks

#if NATIVE_LINUX || NATIVE_MAC
// redraw.h's tick: a new notice, or one whose time ran out, makes the workspace draw again. While
// banners show, ian_draw asks for the frames after that.
static void ian_rd_tick(void) {
    int on = ian_on();
    int changed = ian_poll() && on;
    changed |= ian_expire(oncord_now_ms());
    if (!on && ian_n) {
        ian_n = 0;
        changed = 1;
    }
    if (changed) rd_redraw(IAN_VIEW);
}
#endif

// The first frame either hook sees, on Phoenix's UI thread
static void ian_started(void) {
    static int started;
    if (started) return;
    started = 1;
    // not at install: short-lived Discord.exe helpers load oncord too, and mustn't take the pid
    // file
    ian_say_active((int)getpid());
#if NATIVE_WINDOWS
    if (!SetTimer(NULL, 0, 250, ian_tick)) LOG("InAppNotices: no timer\n");
#else
    rd_start();   // Linux: the Poller::wait hook; macOS: dispatch_after_f on the main queue
#endif
}

// After the main window's overlays are built (overlay.h).
static void ian_list_cb(struct ov_vec *v, void *window, void **cx) {
    (void)window;
    ian_started();
    if (cx) rd_view(IAN_VIEW, cx);
    if (!ian_gave_up) ian_draw(v, cx);
}

static void ian_install(const struct native_build *b) {
    ian_b = b;
    path_of(ian_path, sizeof ian_path, "native-notices.txt");
    path_of(ian_active_path, sizeof ian_active_path, "native-notices-active");
    ian_poll();   // from here on: what was there before is old
    ian_find_tokens();
    if (b->fn[IAN_APP_NOTIFY].addr) rd_set_notify(NATIVE_AT(b, IAN_APP_NOTIFY));
#if NATIVE_LINUX
    // the tick, without CallTimer or SpotifyControls (rd_set_wait hooks once)
    if (b->fn[IAN_WAIT].addr) rd_set_wait(b, IAN_WAIT);
#endif
#if NATIVE_LINUX || NATIVE_MAC
    rd_on_tick(ian_rd_tick);
#endif
    if (ov_on_list(b, IAN_OVERLAYS, ian_list_cb)) {
        fprintf(stderr, "[oncord] InAppNotices: couldn't hook the overlays, off\n");
        return;
    }
    LOG("InAppNotices: hooked the overlays, reading %s\n", ian_path);
    // signed out: the sign-in screen (optional, as are the parts it needs)
#if NATIVE_MAC
    static const int need[] = {NODE_NEW, NODE_ADD, TRANSLATE};
    ian_nodes = b->fn[IAN_AUTH_PAGE].addr && b->fn[IAN_NODE_STYLE].addr && b->fn[IAN_NTEXT_STYLE].addr &&
        b->fn[IAN_NTEXT_COLOR].addr && b->fn[IAN_NTEXT_SET].addr;
#else
    static const int need[] = {NODE_NEW, NODE_ADD, TEXT_STYLE, TEXT_COLOR, TEXT_SET, TRANSLATE};
    ian_nodes = b->fn[IAN_AUTH_PAGE].addr && b->fn[IAN_NODE_STYLE].addr;
#endif
    for (size_t i = 0; ian_nodes && i < sizeof need / sizeof *need; i++) ian_nodes = fits(B, need[i]);
    int auth = ian_nodes && !ov_on_auth(b, IAN_AUTH_PAGE, ian_auth_cb);
    LOG("InAppNotices: %s\n", auth ? "hooked the sign-in screen" : "no banners on the sign-in screen");
}

NATIVE_PLUGIN(in_app_notices, "InAppNotices", IAN_BUILDS, IAN_NFN, IAN_NDATA, ian_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&in_app_notices)
