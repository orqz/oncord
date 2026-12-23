// SPDX-License-Identifier: GPL-3.0-or-later
// PinDMs: DMs in named groups at the top of the DM list, each under its title. The groups are in native-pin-dms.txt (plugin.py).

// PD_ORDER   gives the DMs' ids in the order they show; everything asks it (rows, selection,
//            Alt+arrow). The hook returns a copy with the groups' DMs first, and never adds or
//            leaves out an id.
// PD_SYNC    rebuilds the list's items (PD_ITEMS) when something changed. A new file is taken over
//            only here, so the items and the rows agree on the order.
// PD_ROW     builds a row. The first DM of a group goes into a column of ours, below the title. The
//            list measures the rows it draws.
// PD_REGION  draws the sidebar, a view of its own: notifying the workspace runs the sync, but the
//            new order shows only once the sidebar is notified too (pd_tick).

// Anything unexpected (a length, a flag, no memory) leaves Phoenix's list as it is.

#include "native.addr.h"
#include "../../preload/native/chat_rows.h"   // colours
#include "../../preload/native/redraw.h"
#include "../../preload/native/text_colour.h"

#define PD_NAME "PinDMs"
#define PD_VIEW 3              // redraw.h's slot: the sidebar, which draws the DM list
#define PD_REGION_KIND 0x1358  // u8 in a region's view: which one it is
#define PD_SIDEBAR 1
#define PD_MAX_GROUPS 16
#define PD_MAX_DMS 20000       // more ids than this isn't a DM list we know
#define PD_COPIES 8
#define PD_OTHERS "Other"      // the title over the DMs in no group
#define PD_TITLE_HEIGHT 36     // the guess for a title; the list measures the real one
#define PD_TITLE_STYLE 15      // Mana text style: a description's

// ---------------------------------------------------------------- the file

struct pd_member {
    uint64_t id;
    uint32_t group, rank;      // rank: the place in the group, 0 for Phoenix's order
};
struct pd_groups {
    struct pd_member *dm;      // open addressing, mask + 1 slots, id 0 = empty
    size_t mask, ndms;
    const char *name[PD_MAX_GROUPS];   // interned: Phoenix's texts point at them
    uint32_t rgba[PD_MAX_GROUPS];      // 0: the theme's colour
};
static char pd_path[512];
static struct timespec pd_mtime;
static struct pd_groups pd_file;   // as last read
static struct pd_groups pd_now;    // what the list shows; without members, Phoenix's own list
static int pd_fresh;               // pd_file is newer than pd_now
static uint32_t pd_reads;          // how often the file was read
static int pd_was_on;
static uint32_t pd_version;        // counts the changes of pd_now

// The slot of a channel id, or the empty one where it would go.
static struct pd_member *pd_slot(const struct pd_groups *g, uint64_t id) {
    size_t i = cr_slot(id, g->mask);
    while (g->dm[i].id && g->dm[i].id != id) i = (i + 1) & g->mask;
    return &g->dm[i];
}

// "#<group>\t<RRGGBB or ->\t<name>" and "<channel id>\t<group>\t<rank>" lines.
static void pd_read(FILE *f) {
    struct pd_groups g = {0};
    size_t slots = nf_slots(nf_lines(f));   // at most half full
    g.dm = calloc(slots, sizeof *g.dm);
    g.mask = slots - 1;
    char *line = NULL;
    size_t cap = 0;
    ssize_t got;
    while (g.dm && (got = getline(&line, &cap, f)) > 0 && line[got - 1] == '\n') {
        line[--got] = 0;
        if (got && line[got - 1] == '\r') line[--got] = 0;
        char *second = strchr(line, '\t'), *third = second ? strchr(second + 1, '\t') : NULL;
        if (!third) continue;
        *second++ = 0;
        *third++ = 0;
        char *end;
        if (line[0] == '#') {
            unsigned long long k = strtoull(line + 1, &end, 10);
            if (*end || end == line + 1 || k >= PD_MAX_GROUPS || !*third) continue;
            g.name[k] = intern(third, strlen(third)).p;
            g.rgba[k] = cr_rgb(second);
            continue;
        }
        struct pd_member m = {strtoull(line, &end, 10), 0, 0};
        if (!m.id || *end) continue;
        unsigned long long k = strtoull(second, &end, 10);
        if (*end || end == second || k >= PD_MAX_GROUPS || !g.name[k]) continue;
        m.group = (uint32_t)k;
        m.rank = (uint32_t)strtoull(third, NULL, 10);
        struct pd_member *to = pd_slot(&g, m.id);
        g.ndms += !to->id;
        *to = m;
    }
    free(line);
    if (!g.dm) return;
    if (pd_file.dm != pd_now.dm) free(pd_file.dm);
    pd_file = g;
    pd_fresh = 1;
    pd_reads++;
}

// Reads the file if it changed. 1: the list has to be built again.
static int pd_poll(void) {
    FILE *f = nf_changed(pd_path, &pd_mtime, NULL);   // no file yet: no groups
    if (f) {
        pd_read(f);
        fclose(f);
    }
    return pd_fresh || native_on(PD_NAME) != pd_was_on;
}

// Shows what was read. Only from the sync, see the top.
static int pd_take(void) {
    if (!pd_poll()) return 0;
    if (pd_now.dm != pd_file.dm) free(pd_now.dm);
    pd_was_on = native_on(PD_NAME);
    pd_now = pd_was_on ? pd_file : (struct pd_groups){0};
    pd_fresh = 0;
    pd_version++;
    return 1;
}

// ---------------------------------------------------------------- the order

struct pd_ids {
    const uint64_t *p;
    size_t n;
};
struct pd_copy {
    uint64_t *from, *ids;      // Phoenix's order, ours
    int *group;                // each of ours' group, -1 for none
    size_t n;
    uint32_t version;
};
static struct pd_copy pd_copies[PD_COPIES];   // Phoenix may still read the last ones
static int pd_next_copy;
static const struct pd_copy *pd_last;         // what the last PD_ORDER call returned, NULL: Phoenix's

static const struct pd_member *pd_find(uint64_t id) {
    const struct pd_member *m = pd_now.ndms && id ? pd_slot(&pd_now, id) : NULL;
    return m && m->id ? m : NULL;
}

// Fills c->ids: group by group, then the rest, each in Phoenix's order or by rank. 1 when every id
// went in.
static int pd_arrange(struct pd_copy *c) {
    size_t at = 0;
    for (int g = 0; g <= PD_MAX_GROUPS; g++) {
        int want = g < PD_MAX_GROUPS ? g : -1;
        if (want >= 0 && !pd_now.name[want]) continue;
        size_t first = at;
        for (size_t i = 0; i < c->n; i++) {
            const struct pd_member *m = pd_find(c->from[i]);
            if ((m ? (int)m->group : -1) != want) continue;
            size_t k = at++;
            if (m && m->rank)
                for (; k > first && pd_find(c->ids[k - 1])->rank > m->rank; k--) c->ids[k] = c->ids[k - 1];
            c->ids[k] = c->from[i];
            c->group[at - 1] = want;
        }
    }
    return at == c->n;
}

static struct pd_ids pd_order(struct pd_ids in) {
    pd_last = NULL;
    if (!pd_now.ndms || !in.p || !in.n || in.n > PD_MAX_DMS || (uintptr_t)in.p % 8) return in;
    for (int i = 0; i < PD_COPIES; i++) {
        struct pd_copy *c = &pd_copies[i];
        if (c->ids && c->n == in.n && c->version == pd_version && !memcmp(c->from, in.p, in.n * 8)) {
            pd_last = c;
            return (struct pd_ids){c->ids, c->n};
        }
    }
    struct pd_copy new = {malloc(in.n * 8), malloc(in.n * 8), malloc(in.n * sizeof(int)), in.n, pd_version};
    int ok = new.from && new.ids && new.group;
    if (ok) {
        memcpy(new.from, in.p, in.n * 8);
        ok = pd_arrange(&new);
    }
    if (!ok) {
        free(new.from);
        free(new.ids);
        free(new.group);
        return in;
    }
    struct pd_copy *c = &pd_copies[pd_next_copy];
    pd_next_copy = (pd_next_copy + 1) % PD_COPIES;
    free(c->from);
    free(c->ids);
    free(c->group);
    *c = new;
    pd_last = c;
    return (struct pd_ids){c->ids, c->n};
}

// The title over DM i of the last order: a group, PD_MAX_GROUPS for the DMs after the groups, or -1
static int pd_title(size_t i) {
    if (!pd_last || i >= pd_last->n) return -1;
    int g = pd_last->group[i], before = i ? pd_last->group[i - 1] : -1;
    if (g == before) return -1;
    return g < 0 ? PD_MAX_GROUPS : g;
}

// ---------------------------------------------------------------- the list's items

struct pd_item {               // what the list compares to see which rows changed
    uint64_t key, zero;
    uint32_t height;           // in quarter pixels
    uint32_t flags;
};
struct pd_items {
    uint64_t cap;
    struct pd_item *p;
    uint64_t n;
};

// Makes room for the titles. The version in the last quarter pixels makes the list build a title's
// row again when only its name or colour changed. from: PD_ITEMS' input.
static void pd_heights(struct pd_items *v, void *const *from) {
    if (!pd_last || !v->p || from[2] || *(const uint8_t *)from[3]) return;
    uint64_t top = *(const uint64_t *)from[4];
    if (top > v->n || v->n - top != pd_last->n + 1) return;   // the DMs and the space after them
    for (size_t i = 0; i < pd_last->n; i++)
        if (pd_title(i) >= 0) v->p[top + i].height += PD_TITLE_HEIGHT * 4 + pd_version % 4;
}

// ---------------------------------------------------------------- the title

// Where things are in a Div and a style: in_app_notices/native.c has the same.
#define PD_DIV_INTER 0x8
#define PD_INTER_STYLE 0x448
#define PD_DIV_CHILDREN 0x40
#define PD_S_PADDING 0x198     // top, right, bottom, left
#define PD_S_SIZE 0x1e8        // width, height
#define PD_S_DISPLAY 0x277     // u8: 1 flex
#define PD_S_DIRECTION 0x278   // u8: 1 column

typedef uint8_t pd_buf[0x400] __attribute__((aligned(16)));   // bigger than a Div or a Text
typedef void *(*pd_div_new_fn)(void *out, const void *location);
typedef void *(*pd_into_any_fn)(void *out, void *from);
typedef void (*pd_push_fn)(void *children, void *any);
typedef void *(*pd_text_new_fn)(void *out, uint32_t style, void *text, const void *location);

static const struct native_build *pd_b;
static long pd_token = -1;     // the theme's "text-muted"

static void pd_find_token(void) {
    if (!B->token_names || !B->ntokens) return;
    // only if the names are the ones this build should have (as QuickCSS checks)
    const struct str *names = (const struct str *)(base + B->token_names);
    uint64_t h = 0xcbf29ce484222325ull;
    long found = -1;
    for (uint32_t i = 0; i < B->ntokens; i++) {
        if (names[i].n > 128) return;
        for (size_t k = 0; k <= names[i].n; k++)
            h = (h ^ (k < names[i].n ? (uint8_t)names[i].p[k] : '\n')) * 0x100000001b3ull;
        if (names[i].n == 10 && !memcmp(names[i].p, "text-muted", 10)) found = i;
    }
    if (h == B->tokens_fnv) pd_token = found;
}

static uint32_t pd_muted(void **cx) {
    if (pd_token >= 0 && pd_b->fn[PD_THEME].addr && cx && *cx) {
        const uint8_t *theme = ((uint8_t *(*)(void *))NATIVE_AT(pd_b, PD_THEME))(*cx);
        const uint32_t *t = theme ? theme_colours(theme + THEME_COLOURS) : NULL;
        if (t) return t[pd_token];
    }
    return 0xa0a0aaff;   // Discord's dark theme
}

static void pd_px(uint8_t *s, int field, float v) {   // Some(Length): tag 0 for pixels, then the f32
    memset(s + field, 0, 4);
    memcpy(s + field + 4, &v, 4);
}

static uint8_t *pd_div(uint8_t *out) {   // a new Div; its style
    CALL_OUT((pd_div_new_fn)NATIVE_AT(pd_b, PD_DIV_NEW), out, (const void *)(base + B->div_location));
    uint8_t *inter = *(uint8_t **)(out + PD_DIV_INTER);
    return inter ? *(uint8_t **)(inter + PD_INTER_STYLE) : NULL;
}

static void pd_push(uint8_t *div, void *any) {
    ((pd_push_fn)NATIVE_AT(pd_b, PD_CHILDREN_PUSH))(div + PD_DIV_CHILDREN, any);
}

// Puts the row (an AnyElement, 32 bytes, moved) below a title, in its place.
static void pd_wrap(uint8_t *row, const char *name, uint32_t rgba) {
    static pd_buf column, line, text;
    uint8_t any[32] __attribute__((aligned(16)));
    uint8_t *cs = pd_div(column), *ls = pd_div(line);
    if (!cs || !ls) return;
    uint32_t whole = 2;   // Some(Length): tag 2 for a fraction
    float one = 1.0f;
    memcpy(cs + PD_S_SIZE, &whole, 4);
    memcpy(cs + PD_S_SIZE + 4, &one, 4);
    cs[PD_S_DISPLAY] = 1;
    cs[PD_S_DIRECTION] = 1;
    pd_px(ls, PD_S_PADDING + 0, 14);
    pd_px(ls, PD_S_PADDING + 8, 8);
    pd_px(ls, PD_S_PADDING + 16, 4);
    pd_px(ls, PD_S_PADDING + 24, 16);

    uint64_t shared[3] = {24, (uint64_t)(uintptr_t)name, strlen(name)};   // SharedString: a &'static str
    memset(text, 0, sizeof text);
    CALL_OUT((pd_text_new_fn)NATIVE_AT(pd_b, PD_TEXT_NEW), text, PD_TITLE_STYLE, shared, (const void *)(base + B->div_location));
    text_colour(text, rgba);

    CALL_OUT((pd_into_any_fn)NATIVE_AT(pd_b, PD_TEXT_INTO_ANY), any, text);
    pd_push(line, any);
    CALL_OUT((pd_into_any_fn)NATIVE_AT(pd_b, PD_DIV_INTO_ANY), any, line);
    pd_push(column, any);
    memcpy(any, row, 32);
    pd_push(column, any);
    CALL_OUT((pd_into_any_fn)NATIVE_AT(pd_b, PD_DIV_INTO_ANY), any, column);
    memcpy(row, any, 32);
}

// ---------------------------------------------------------------- the hooks

typedef void (*pd_sync_fn)(void *workspace, void *view, uint64_t *section, uint8_t active, uint8_t changed, void *nav,
    void **cx);
static pd_sync_fn pd_orig_sync;

static void pd_sync(void *workspace, void *view, uint64_t *section, uint8_t active, uint8_t changed, void *nav,
    void **cx) {
    static int rebuild;
    if (cx) rd_start();
    rebuild |= pd_take();
    if (rebuild && active && section && !section[0]) {   // the DM list is the one showing
        changed = 1;
        rebuild = 0;
        LOG("PinDMs: the DM list gets its new order\n");
    }
    pd_orig_sync(workspace, view, section, active, changed, nav, cx);
}

typedef void *(*pd_region_fn)(void *out, const uint8_t *view, void *window, void **cx);
static pd_region_fn pd_orig_region;

static __attribute__((used)) void *pd_region(void *out, const uint8_t *view, void *window, void **cx) {
    if (view && cx && view[PD_REGION_KIND] == PD_SIDEBAR) rd_view(PD_VIEW, cx);
    return CALL_OUT(pd_orig_region, out, view, window, cx);
}

typedef void *(*pd_items_fn)(void *out, void *from);
static pd_items_fn pd_orig_items;

static __attribute__((used)) void *pd_items(void *out, void *from) {
    void *r = CALL_OUT(pd_orig_items, out, from);
    if (out && from) pd_heights(out, from);
    return r;
}

// slots: the rows above the DMs, a Vec and a flag for one more; the heading comes after them
struct pd_slots {
    uint64_t cap, ptr, n;
    uint8_t more;
};
// Adds the title to a row Phoenix just built.
static __attribute__((used)) void pd_row_after(void *out, size_t index, const struct pd_slots *slots, void **cx) {
    const struct pd_copy *order = pd_last;   // building a DM's row asked for the order
    size_t top = slots ? (size_t)slots->n + slots->more + 1 : 0;
    int title = order && out && slots && slots->more <= 1 && index >= top ? pd_title(index - top) : -1;
    if (title == PD_MAX_GROUPS) pd_wrap(out, PD_OTHERS, pd_muted(cx));
    else if (title >= 0) pd_wrap(out, pd_now.name[title], pd_now.rgba[title] ? pd_now.rgba[title] : pd_muted(cx));
    pd_last = NULL;
}

#if NATIVE_WINDOWS
// The ids come back in rax:rdx, which C can't return on Windows.
__attribute__((used)) void *oncord_pd_orig_order;
void oncord_pd_order_stub(void);
__attribute__((used)) void oncord_pd_order(struct pd_ids *ids) { *ids = pd_order(*ids); }
__asm__(
    ".text\n"
    ".globl oncord_pd_order_stub\n"
    ".def oncord_pd_order_stub; .scl 2; .type 32; .endef\n"
    ".seh_proc oncord_pd_order_stub\n"
    "oncord_pd_order_stub:\n"
    "    sub $0x38, %rsp\n"
    "    .seh_stackalloc 0x38\n"
    "    .seh_endprologue\n"
    "    call *oncord_pd_orig_order(%rip)\n"
    "    mov %rax, 0x20(%rsp)\n"
    "    mov %rdx, 0x28(%rsp)\n"
    "    lea 0x20(%rsp), %rcx\n"
    "    call oncord_pd_order\n"
    "    mov 0x20(%rsp), %rax\n"
    "    mov 0x28(%rsp), %rdx\n"
    "    add $0x38, %rsp\n"
    "    ret\n"
    ".seh_endproc\n");
#define PD_ORDER_DETOUR ((void *)oncord_pd_order_stub)
#define PD_ORDER_ORIG oncord_pd_orig_order
#else
typedef struct pd_ids (*pd_order_fn)(void *workspace, void *app);
static void *pd_orig_order;
static struct pd_ids pd_order_hook(void *workspace, void *app) {
    return pd_order(((pd_order_fn)pd_orig_order)(workspace, app));
}
#define PD_ORDER_DETOUR ((void *)pd_order_hook)
#define PD_ORDER_ORIG pd_orig_order
#endif

#if NATIVE_MAC
// arm64: out comes in x8. PD_ITEMS' and PD_REGION's stubs make it the first argument. PD_ROW has
// one argument more than CALL_OUT passes, so its stub runs the trampoline itself, then
// pd_row_after.
__attribute__((used, visibility("hidden"))) void *oncord_pd_orig_row;
// clang-format off: the #if inside the string list would push every line after it right
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_pd_items_thunk\n"
    "_oncord_pd_items_thunk:\n"    // items(out: x8, from: x0)
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _pd_items\n"
    ".private_extern _oncord_pd_region_thunk\n"
    "_oncord_pd_region_thunk:\n"   // region(out: x8, view: x0, window: x1, cx: x2)
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _pd_region\n"
    ".private_extern _oncord_pd_row_stub\n"
    "_oncord_pd_row_stub:\n"       // row(out: x8, workspace: x0, view, index: x2, slots: x3, nav, cx: x5)
    "    .cfi_startproc\n"
    "    stp x29, x30, [sp, #-0x30]!\n"
    "    mov x29, sp\n"
    "    .cfi_def_cfa w29, 0x30\n"
    "    .cfi_offset w30, -0x28\n"
    "    .cfi_offset w29, -0x30\n"
    "    stp x19, x20, [sp, #0x10]\n"
    "    .cfi_offset w19, -0x20\n"
    "    .cfi_offset w20, -0x18\n"
    "    stp x21, x22, [sp, #0x20]\n"
    "    .cfi_offset w21, -0x10\n"
    "    .cfi_offset w22, -0x8\n"
    "    mov x19, x8\n"
    "    mov x20, x2\n"
    "    mov x21, x3\n"
    "    mov x22, x5\n"
    "    adrp x16, _oncord_pd_orig_row@PAGE\n"
    "    ldr x16, [x16, _oncord_pd_orig_row@PAGEOFF]\n"
#if defined(__arm64e__)
    "    blraaz x16\n"             // the trampoline is a signed pointer there (CODE)
#else
    "    blr x16\n"
#endif
    "    mov x0, x19\n"
    "    mov x1, x20\n"
    "    mov x2, x21\n"
    "    mov x3, x22\n"
    "    bl _pd_row_after\n"
    "    ldp x21, x22, [sp, #0x20]\n"
    "    ldp x19, x20, [sp, #0x10]\n"
    "    ldp x29, x30, [sp], #0x30\n"
    "    ret\n"
    "    .cfi_endproc\n");
// clang-format on
void oncord_pd_row_stub(void);
void oncord_pd_items_thunk(void);
void oncord_pd_region_thunk(void);
#define PD_ROW_DETOUR ((void *)oncord_pd_row_stub)
#define PD_ROW_ORIG oncord_pd_orig_row
#define PD_ITEMS_DETOUR ((void *)oncord_pd_items_thunk)
#define PD_REGION_DETOUR ((void *)oncord_pd_region_thunk)
#else
typedef void *(*pd_row_fn)(void *out, void *workspace, void *view, size_t index, const struct pd_slots *slots, void *nav,
    void **cx);
static void *pd_orig_row;
static void *pd_row(void *out, void *workspace, void *view, size_t index, const struct pd_slots *slots, void *nav,
    void **cx) {
    void *r = ((pd_row_fn)pd_orig_row)(out, workspace, view, index, slots, nav, cx);
    pd_row_after(out, index, slots, cx);
    return r;
}
#define PD_ROW_DETOUR ((void *)pd_row)
#define PD_ROW_ORIG pd_orig_row
#define PD_ITEMS_DETOUR ((void *)pd_items)
#define PD_REGION_DETOUR ((void *)pd_region)
#endif

static void pd_tick(void) {
    static uint32_t seen;
    static int again;   // a second time, should the first have come to nothing
    pd_poll();
    uint32_t state = pd_reads * 2 + (native_on(PD_NAME) != 0);
    if (state != seen) {
        seen = state;
        again = 2;
        LOG("PinDMs: groups changed, drawing the sidebar again\n");
    }
    if (again) {
        again--;
        rd_redraw(PD_VIEW);
    }
}

// The sync goes in last: without it no groups are ever taken over, and the other hooks do nothing.
static void pd_install(const struct native_build *b) {
    pd_b = b;
    path_of(pd_path, sizeof pd_path, "native-pin-dms.txt");
    pd_find_token();
    PD_ROW_ORIG = native_hook(b, PD_ROW, PD_ROW_DETOUR);
    if (PD_ROW_ORIG) pd_orig_items = (pd_items_fn)native_hook(b, PD_ITEMS, PD_ITEMS_DETOUR);
    if (pd_orig_items) PD_ORDER_ORIG = native_hook(b, PD_ORDER, PD_ORDER_DETOUR);
    if (PD_ORDER_ORIG) pd_orig_region = (pd_region_fn)native_hook(b, PD_REGION, PD_REGION_DETOUR);
    if (pd_orig_region) pd_orig_sync = (pd_sync_fn)native_hook(b, PD_SYNC, (void *)pd_sync);
    if (!pd_orig_sync) {
        fprintf(stderr, "[oncord] PinDMs: couldn't hook the DM list, off\n");
        return;
    }
    rd_set_notify(NATIVE_AT(b, PD_NOTIFY));
#if NATIVE_LINUX
    if (b->fn[PD_WAIT].addr) rd_set_wait(b, PD_WAIT);
#endif
    rd_on_tick(pd_tick);
    LOG("PinDMs: hooked the DM list, reading %s\n", pd_path);
}

NATIVE_PLUGIN(pin_dms, "PinDMs", PD_BUILDS, PD_NFN, PD_NDATA, pd_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&pin_dms)
