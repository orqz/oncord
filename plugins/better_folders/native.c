// SPDX-License-Identifier: GPL-3.0-or-later
// BetterFolders: the servers of open folders in a bar beside the server list, and opening a folder
// closes the others. The sidebar and closeOthers options of Vencord's betterFolders.

// The hook on the folder's click listener saves the others closed with Phoenix's own setter, then
// the listener opens the clicked one and redraws the list. The keyboard and the folder's menu go
// through another function, so they close nothing.

#include "native.addr.h"
#include "../../preload/native/mouse.h"

typedef void (*bf_click_fn)(void *closure, uint8_t *rail, void *event, void *cx);
typedef void *(*bf_client_fn)(void *cx);
typedef void *(*bf_store_fn)(void *client);
typedef void (*bf_set_open_fn)(void *store, uint64_t folder, uint8_t open);

static const struct native_build *bf_b;
static bf_click_fn bf_orig_click;

static int bf_close_others;

static void bf_load(void) {
    const char *v = native_setting("BetterFolders", "closeOthers", "bool");
    bf_close_others = v && v[0] == '1';
}

// Rail's set of open folders (hashbrown's RawTable, as contains() reads it)
struct bf_set {
    const uint8_t *ctrl;
    size_t mask, growth_left, items;
};
#define BF_MOST 256

// Fills ids[] with the open folders and returns how many, -1 if the set looks wrong.
static int bf_open_ids(const struct bf_set *set, uint64_t *ids) {
    size_t buckets = set->mask + 1;
    if (!set->ctrl || !set->items) return 0;
    if ((buckets & set->mask) || buckets > (1u << 16) || set->items > buckets || set->items > BF_MOST) return -1;
    int n = 0;
    for (size_t i = 0; i < buckets; i++)
        if (!(set->ctrl[i] & 0x80)) {           // in use: its id sits below the control bytes
            if (n == BF_MOST) return -1;
            ids[n++] = ((const uint64_t *)set->ctrl)[-(ptrdiff_t)i - 1];
        }
    return (size_t)n == set->items ? n : -1;
}

static void bf_before_click(void *closure, uint8_t *rail, void *cx) {
    if (!native_on("BetterFolders")) return;
    bf_load();
    if (!bf_close_others || !closure || !rail || !cx) return;
    const uint64_t *clicked = *(const uint64_t *const *)closure;
    if (!clicked) return;
    uint64_t ids[BF_MOST];
    int n = bf_open_ids((const struct bf_set *)(rail + RAIL_OPEN_AT), ids);
    if (n <= 0) return;
    for (int i = 0; i < n; i++)
        if (ids[i] == *clicked) return;          // this click closes it
    void *client = ((bf_client_fn)NATIVE_AT(bf_b, BF_CLIENT))(cx);
    if (!client) return;
    void *store = ((bf_store_fn)NATIVE_AT(bf_b, BF_STORE))(client);
    for (int i = 0; i < n; i++)
        ((bf_set_open_fn)NATIVE_AT(bf_b, BF_SET_OPEN))(store, ids[i], 0);
}

static void bf_click_hook(void *closure, uint8_t *rail, void *event, void *cx) {
    bf_before_click(closure, rail, cx);
    bf_orig_click(closure, rail, event, cx);
}

#if NATIVE_MAC
static bf_click_fn bf_orig_click2;
static void bf_click2_hook(void *closure, uint8_t *rail, void *event, void *cx) {
    bf_before_click(closure, rail, cx);
    bf_orig_click2(closure, rail, event, cx);
}
#endif

// The second bar. The list draws its folders closed (rl_bar.folded) and the bar beside it draws the
// open ones with the same function, so its tiles are Phoenix's own: icon, badge, pill, menu, click.

typedef uint8_t (*bar_density_fn)(const void *key);
typedef void (*bar_reload_fn)(uint8_t *rail, void **cx);
typedef void *(*bar_motion_fn)(void *out, void *id, uint32_t open, void *window, void *app, const void *location);
typedef void *(*bar_note_fn)(void *out, uint32_t window_lo, uint32_t window_hi, void *app, const void *folder, void *motion);
typedef void (*bar_settle_fn)(uint32_t window_lo, uint32_t window_hi, void *app, void *what);
typedef void (*bar_stop_fn)(void *closure, const void *event, void *window, void *app);

static int bar_wide;                 // the window makes room for it
static int bar_pointed;              // the pointer was on it when the left button went down
static const void *bar_density_key;
static bar_motion_fn bar_orig_motion;
static bar_note_fn bar_orig_note;
static bar_settle_fn bar_orig_settle;

static int bar_wanted(void) {
    if (!native_on("BetterFolders")) return 0;
    const char *v = native_setting("BetterFolders", "sidebar", "bool");
    return v && v[0] == '1';
}

static float bar_one_width(void) {
    static const float widths[] = {64, 72, 80};
    uint8_t density = ((bar_density_fn)NATIVE_AT(bf_b, BF_DENSITY))(bar_density_key);
    return widths[density < 3 ? density : 1];
}

// In place of BF_WIDTH
__attribute__((noinline)) static float bar_width(void) {
    uint64_t back = (uint64_t)((uintptr_t)RAW(__builtin_return_address(0)) - base);
    float w = bar_one_width();
    if (bar_wide)
        for (size_t i = 0; i < sizeof BF_WIDE / sizeof *BF_WIDE; i++)
            if (BF_WIDE[i] == back) return 2 * w;
    return w;
}

// Does the call that returns to `back` call BF_WIDTH?
static __attribute__((unused)) int bar_calls_width(uint64_t back) {
    const uint8_t *width = (const uint8_t *)(base + bf_b->fn[BF_WIDTH].addr), *p = (const uint8_t *)(base + back);
#if NATIVE_MAC
    uint32_t op = 0x25;                           // bl, or bl to a b
    p -= 4;
    for (int k = 0; k < 2 && p != width; k++, op = 5) {
        uint32_t ins;
        memcpy(&ins, p, 4);
        if (ins >> 26 != op) return 0;
        p += ((int32_t)(ins << 6) >> 6) * 4ll;
    }
    return p == width;
#else
    int32_t off;
#if NATIVE_LINUX
    if (p[-6] != 0xff || p[-5] != 0x15) return 0;   // call [rip + off]
    const uint8_t *to;
    memcpy(&off, p - 4, 4);
    memcpy(&to, p + off, 8);
    return to == width;
#else
    if (p[-5] != 0xe8) return 0;
    memcpy(&off, p - 4, 4);
    return p + off == width;
#endif
#endif
}

// The key that BF_WIDTH loads
static const void *bar_find_key(const uint8_t *fn) {
#if NATIVE_MAC
    uint32_t adrp, add;
    memcpy(&adrp, fn + 8, 4), memcpy(&add, fn + 12, 4);
    int64_t pages = (int32_t)((adrp >> 5 & 0x7ffff) << 2 | (adrp >> 29 & 3)) << 11 >> 11;
    return (const void *)(((uintptr_t)(fn + 8) & ~(uintptr_t)0xfff) + (uintptr_t)(pages * 4096) + (add >> 10 & 0xfff));
#else
    int32_t off;
    int end = NATIVE_LINUX ? 8 : 11;              // of the lea
    memcpy(&off, fn + end - 4, 4);
    return fn + end + off;
#endif
}

// How far a folder has opened and how visible its servers are is kept once for each folder. The list,
// which draws it closed, and the bar would move that back and forth, so the list leaves it alone.
static void *bar_motion(void *out, void *id, uint32_t open, void *window, void *app, const void *location) {
    if (!rl_bar.drawing) return CALL_OUT(bar_orig_motion, out, id, open, window, app, location);
    memset(out, 0, 10);       // closed, and at rest. The id's name is a literal: nothing to free
    return out;
}
static void *bar_note(void *out, uint32_t window_lo, uint32_t window_hi, void *app, const void *folder, void *motion) {
    if (!rl_bar.drawing) return CALL_OUT(bar_orig_note, out, window_lo, window_hi, app, folder, motion);
    return out;               // the drawer doesn't look at it
}
static void bar_settle(uint32_t window_lo, uint32_t window_hi, void *app, void *what) {
    if (!rl_bar.drawing) bar_orig_settle(window_lo, window_hi, app, what);
}
#if NATIVE_MAC
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_bar_motion_thunk\n"
    "_oncord_bar_motion_thunk:\n"   // (out: x8, then as above from x0)
    "    mov x5, x4\n"
    "    mov x4, x3\n"
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_bar_motion\n"
    ".p2align 2\n"
    ".private_extern _oncord_bar_note_thunk\n"
    "_oncord_bar_note_thunk:\n"
    "    mov x5, x4\n"
    "    mov x4, x3\n"
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_bar_note\n");
void oncord_bar_motion_thunk(void), oncord_bar_note_thunk(void);
__attribute__((used, visibility("hidden"))) void *oncord_bar_motion(void *out, void *id, uint32_t open, void *window,
    void *app, const void *location) {
    return bar_motion(out, id, open, window, app, location);
}
__attribute__((used, visibility("hidden"))) void *oncord_bar_note(void *out, uint32_t window_lo, uint32_t window_hi,
    void *app, const void *folder, void *motion) {
    return bar_note(out, window_lo, window_hi, app, folder, motion);
}
#define BAR_MOTION ((void *)oncord_bar_motion_thunk)
#define BAR_NOTE ((void *)oncord_bar_note_thunk)
#else
#define BAR_MOTION ((void *)bar_motion)
#define BAR_NOTE ((void *)bar_note)
#endif

// No tile leaves the bar: a drag starts with a move while the button is down, which gets no further.
static void bar_hear(int which, const struct ms_event *e) {
    (void)which;
    if (e->kind != MS_MOVE) return;
    if (!e->held) bar_pointed = e->over;
    else if (bar_pointed) ((bar_stop_fn)NATIVE_AT(bf_b, BF_STOP))(NULL, NULL, NULL, e->app);
}

// The list's tiles are 16 bytes each: the kind, the folder's place at +8. A folder is 0x48 bytes:
// its first word is -1 for a server without one, its id is at +0x38.
#define BAR_KIND_FOLDER 10
#define BAR_FOLDERS_AT 0x398   // in the view: pointer, number
#define BAR_OVERFLOW 0x270     // StyleRefinement: across, down (u8 each)
#define BAR_HIDDEN 2
#define BAR_SCROLL 3

// The width is the root view's to ask for, so all views around the list are drawn again.
#define BAR_MAX_VIEWS 8
static struct {
    void *app;
    uint32_t id[BAR_MAX_VIEWS][2];
    size_t n;
} bar_views;
static void bar_find_views(const uint8_t *window, void **cx) {
    uint64_t v[3];   // the ids of the views being drawn: capacity, pointer, length
    bar_views.app = cx[0], bar_views.n = 0;
    if (!mem_read(v, window + BX_VIEWS_AT, sizeof v) || v[2] > v[0] || v[2] > BAR_MAX_VIEWS) return;
    if (mem_read(bar_views.id, (const void *)(uintptr_t)v[1], 8 * v[2])) bar_views.n = v[2];
}
static void bar_redraw(void) {
    rd_redraw(RAIL_VIEW);
    for (size_t i = 0; i < bar_views.n; i++) rd_notify(bar_views.app, bar_views.id[i][0], bar_views.id[i][1]);
}

static void bar_measure(uint8_t *rail, void **cx) {
    ((bar_reload_fn)NATIVE_AT(bf_b, BF_RELOAD))(rail, cx);
    const uint8_t *tiles, *folders;
    uint64_t n, nfolders;
    memcpy(&tiles, rail + RAIL_ITEMS_AT, 8);
    memcpy(&n, rail + RAIL_ITEMS_AT + 8, 8);
    memcpy(&folders, rail + BAR_FOLDERS_AT, 8);
    memcpy(&nfolders, rail + BAR_FOLDERS_AT + 8, 8);
    for (uint64_t i = 0; i < n; i++) {
        const uint32_t *tile = (const uint32_t *)(const void *)(tiles + 16 * i);
        if (*tile == BAR_KIND_FOLDER)
            rl_resize(rail, i, rl_height_hook(i, tile, folders, nfolders, rail + RAIL_OPEN_AT, 0, 0, 0));
    }
}

static int bar_is_open(uint8_t *rail, uint64_t tile) {
    uint64_t ids[BF_MOST];
    int n = bf_open_ids((const struct bf_set *)(rail + RAIL_OPEN_AT), ids);
    if (n <= 0) return 0;
    const uint8_t *tiles, *folders;
    uint64_t kind_at, nfolders;
    memcpy(&tiles, rail + RAIL_ITEMS_AT, 8);
    memcpy(&folders, rail + BAR_FOLDERS_AT, 8);
    memcpy(&nfolders, rail + BAR_FOLDERS_AT + 8, 8);
    tiles += 16 * tile;
    memcpy(&kind_at, tiles + 8, 8);
    if (*(const uint32_t *)(const void *)tiles != BAR_KIND_FOLDER || kind_at >= nfolders) return 0;
    int64_t first;
    uint64_t id;
    memcpy(&first, folders + 0x48 * kind_at, 8);
    memcpy(&id, folders + 0x48 * kind_at + 0x38, 8);
    if (first == -1) return 0;
    for (int k = 0; k < n; k++)
        if (ids[k] == id) return 1;
    return 0;
}

static void bar_full_height(uint8_t *style) {
    uint32_t part = 2;
    float all = 1;
    memcpy(style + BX_SIZE + 8, &part, 4);
    memcpy(style + BX_SIZE + 12, &all, 4);
}

// out: the list as Phoenix drew it, a Div of 0x88 bytes. Becomes a row of it and the bar.
static void bar_beside(void *out, uint8_t *rail, void *window, void **cx) {
    uint64_t ntiles;
    int open = 0;
    memcpy(&ntiles, rail + RAIL_ITEMS_AT + 8, 8);
    for (uint64_t i = 0; rl_bar.folded && i < ntiles && !open; i++) open = bar_is_open(rail, i);
    if (open != bar_wide) {   // the window was measured before this: once more, with the room
        bar_wide = open, bar_pointed = 0;
        bar_find_views(window, cx);
        rd_after(1, bar_redraw);
    }
    if (!open) return;
    bx_box row, bar, list;
    bx_any any;
    uint8_t *rs = bx_row(row, 0), *bs = bx_new(bar), *ls = bx_column(list, 4);
    if (!rs || !bs || !ls) return;
    float w = bar_one_width();
    bar_full_height(rs), bar_full_height(bs);
    bx_len(bs, BX_SIZE, w), bx_len(ls, BX_SIZE, w);
    bx_side(ls, BX_PADDING, BX_BOTTOM, 28);   // the list reaches a little behind the user panel
    bs[BAR_OVERFLOW] = BAR_HIDDEN, bs[BAR_OVERFLOW + 1] = BAR_SCROLL;
    uint8_t *inter = *(uint8_t **)(bar + 8);
    inter[BX_ID_AT] = 2;      // scrolling needs a name
    smol_static(inter + BX_ID_AT + 8, intern("oncord-folders", 14));
    ms_listen(bar, bar_hear, 0);
    for (uint64_t i = 0; i < ntiles; i++) {
        if (!bar_is_open(rail, i)) continue;
        CALL_OUT(rl_orig_item, any, rail, i, 0, 0, NULL, window, cx);
        bx_push(list, any);
    }
    bx_add(bar, list);
    bx_done(out, any);
    bx_push(row, any);
    bx_add(row, bar);
    memcpy(out, row, 0x88);
}

// 0 when the bar can be shown. Otherwise the list stays Phoenix's.
static int bar_install(const struct native_build *b) {
    for (size_t i = 0; i < sizeof BF_WIDE / sizeof *BF_WIDE; i++)
        if (!bar_calls_width(BF_WIDE[i])) return -1;
    uint8_t *width = (uint8_t *)(base + b->fn[BF_WIDTH].addr);
    bar_density_key = bar_find_key(width);
    if (rail_use(b, BF_WAIT)) return -1;
    bar_orig_settle = (bar_settle_fn)native_hook(b, BF_SETTLE, (void *)bar_settle);
    if (bar_orig_settle) bar_orig_note = (bar_note_fn)native_hook(b, BF_NOTE, BAR_NOTE);
    if (bar_orig_note) bar_orig_motion = (bar_motion_fn)native_hook(b, BF_MOTION, BAR_MOTION);
    if (!bar_orig_motion || replace(width, b->fn[BF_WIDTH].len, (void *)bar_width)) return -1;
    ms_is_over = (int (*)(uint64_t, const void *))NATIVE_AT(b, BF_OVER);
    rl_bar.measure = bar_measure;
    rl_bar.beside = bar_beside;
    rl_bar.wanted = bar_wanted;
    return 0;
}

static void bf_install(const struct native_build *b) {
    bf_b = b;
    if (bar_install(b)) fprintf(stderr, "[oncord] BetterFolders: no bar of its own for open folders\n");
    bf_orig_click = (bf_click_fn)native_hook(b, BF_CLICK, (void *)bf_click_hook);
    if (!bf_orig_click) {
        fprintf(stderr, "[oncord] BetterFolders: couldn't hook the folder click, off\n");
        return;
    }
#if NATIVE_MAC
    if (b->fn[BF_CLICK2].addr) {   // the listener's twin
        bf_orig_click2 = (bf_click_fn)native_hook(b, BF_CLICK2, (void *)bf_click2_hook);
        if (!bf_orig_click2) fprintf(stderr, "[oncord] BetterFolders: couldn't hook the second folder click\n");
    }
#endif
    LOG("BetterFolders: hooked the folder click\n");
}

NATIVE_PLUGIN(better_folders, "BetterFolders", BF_BUILDS, BF_NFN, BF_NDATA, bf_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&better_folders)
