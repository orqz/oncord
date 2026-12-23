// SPDX-License-Identifier: GPL-3.0-or-later
// The plugins' entries in right-click menus, shared by MessageMenuAPI and ContextMenuAPI.
// The files it reads and the click lines it writes: docs/native-ipc.md.

// Most rows go in the submenu of one "oncord" row, made when it opens with that menu's constructors.
// The few that Vencord has in the menu itself stand above that row (`top`), and those with a `group`
// go in a submenu of that name. A message's menu also has rows about what was right-clicked in it: a
// picture, an emoji or the marked text (me_target).
// Every (menu, plugin, action) keeps its slot number for good: a server menu's row carries only a
// number, and has to find its entry after the file changed.

#ifndef ONCORD_MENU_ENTRIES_H
#define ONCORD_MENU_ENTRIES_H

#include "chat_rows.h"
#include "viewer.h"

enum {
    ME_MESSAGE,
    ME_PICTURE,                   // these three: in a message's menu, when it was opened on one
    ME_EMOJI,
    ME_TEXT,
    ME_USER,
    ME_SERVER,
    ME_ROLE,
    ME_GROUP,
    ME_BUTTON,                    // not menus: a button on a message, and what runs when the mouse
    ME_HOVER,                     // rests on one (message_bar.h)
    ME_KINDS
};
static const char *const ME_KIND[ME_KINDS] = {"message", "picture", "emoji", "text", "user", "server", "role", "group",
    "button", "hover"};

#define ME_MAX 224                // entries read at most, for all menus together
#define ME_SLOTS 224

enum {
    ME_ALWAYS,
    ME_WHEN_HIDE,
    ME_WHEN_SHOW
};

struct me_entry {
    const char *plugin, *action, *label, *id, *icon_name, *unless;
    uint16_t icon;                // 0xffff: none, or not looked up yet
    int kind, slot, when;
    int needs_send;               // a button that shows only where you may write
    int own_label;                // a button whose label is the message's line in native-button-names.txt
    int top;                      // 0 under "oncord", 1 in the menu itself, 2 there and below `by`
    const char *group;            // the submenu it's in there, or NULL
    const char *by;               // the id of Phoenix's row it goes below, or NULL (a server's menu)
    int picture;                  // a click opens a picture in Phoenix's viewer, where we have that
    int custom;                   // for a server's own emojis only
    int manage;                   // for a server whose menu has Phoenix's Server Settings (me_manage)
};
static int me_manage, me_custom;  // UI thread only
static struct me_entry me_list[ME_MAX];
static size_t me_n;
static char me_path[512];
static struct timespec me_mtime;

struct me_slot {
    const char *plugin, *action;
    int kind;
};
static struct me_slot me_slots[ME_SLOTS];
static int me_nslots;

static int me_slot(const char *plugin, const char *action, int kind) {
    for (int i = 0; i < me_nslots; i++)
        if (me_slots[i].kind == kind && !strcmp(me_slots[i].plugin, plugin) && !strcmp(me_slots[i].action, action))
            return i;
    if (me_nslots == ME_SLOTS) return -1;
    me_slots[me_nslots] = (struct me_slot){plugin, action, kind};
    return me_nslots++;
}

// Re-reads the entries if they changed. Texts are keep()'s: a menu built from old ones may be open.
static void me_reload(void) {
    if (!me_path[0]) cr_path(me_path, sizeof me_path, "native-message-menu.txt");
    int gone;
    FILE *f = nf_changed(me_path, &me_mtime, &gone);
    if (gone) {
        me_n = 0;
        me_mtime = (struct timespec){0, 0};
        return;
    }
    if (!f) return;
    me_n = 0;
    char *line = NULL;
    size_t cap = 0;
    while (me_n < ME_MAX && getline(&line, &cap, f) > 0) {
        line[strcspn(line, "\r\n")] = 0;
        char *field[9] = {line};
        for (int k = 1; k < 9; k++) {
            char *tab = field[k - 1] ? strchr(field[k - 1], '\t') : NULL;
            if (!tab) break;
            *tab = 0;
            field[k] = tab + 1;
        }
        if (!field[2] || !*field[0] || !*field[1] || !*field[2]) continue;
        int kind = ME_MESSAGE;
        if (field[4] && *field[4]) {
            for (kind = 0; kind < ME_KINDS && strcmp(field[4], ME_KIND[kind]); kind++) {}
            if (kind == ME_KINDS) continue;   // a menu this build doesn't know
        }
        struct me_entry *e = &me_list[me_n];
        char id[128];
        snprintf(id, sizeof id, "oncord-%.48s-%.48s", field[0], field[1]);
        e->plugin = kept(field[0]);
        e->action = kept(field[1]);
        e->label = kept(field[2]);
        e->id = kept(id);
        e->icon_name = field[3] && *field[3] ? kept(field[3]) : NULL;
        e->unless = field[6] && *field[6] ? kept(field[6]) : NULL;
        e->needs_send = field[7] && !strcmp(field[7], "send");
        e->own_label = field[7] && !strcmp(field[7], "names");
        e->top = kind >= ME_PICTURE && kind <= ME_TEXT;
        e->group = e->by = NULL;
        e->picture = field[7] && !strcmp(field[7], "picture");
        e->custom = field[7] && !strcmp(field[7], "custom");
        e->manage = field[7] && !strcmp(field[7], "manage");
        if (field[8] && !strncmp(field[8], "top", 3)) {
            e->top = 1;
            if (field[8][3] == '/' && field[8][4]) e->group = kept(field[8] + 4);
        } else if (field[8] && !strncmp(field[8], "by/", 3)) {
            e->by = kept(field[8] + 3);
        }
        e->icon = 0xffff;   // looked up when first shown (the icon list is made late)
        e->kind = kind;
        e->when = !field[5] ? ME_ALWAYS : !strcmp(field[5], "hide") ? ME_WHEN_HIDE
            : !strcmp(field[5], "show")                             ? ME_WHEN_SHOW
                                                                    : ME_ALWAYS;
        e->slot = me_slot(e->plugin, e->action, kind);
        if (e->slot < 0) continue;
        me_n++;
    }
    free(line);
    fclose(f);
    LOG("menu entries: %zu\n", me_n);
}

// When an entry applies

// native-menu-when.txt as a set of keys, one per (entry, id) line.
static uint64_t *me_when_keys;    // open addressing, 0 = empty
static size_t me_when_mask;
static char me_when_path[512];
static struct timespec me_when_mtime;

static uint64_t me_when_key(int kind, const char *plugin, const char *action, uint64_t id) {
    uint64_t h = 0xcbf29ce484222325ull;
    const char *parts[3] = {ME_KIND[kind], plugin, action};
    for (int k = 0; k < 3; k++) {
        for (const char *c = parts[k]; *c; c++) h = (h ^ (uint8_t)*c) * 0x100000001b3ull;
        h = (h ^ '\t') * 0x100000001b3ull;
    }
    h ^= id * 0x9e3779b97f4a7c15ull;
    h ^= h >> 29;
    return h ? h : 1;
}

// Re-reads the file if it changed. The old table is freed: only the UI thread reads it.
static void me_when_reload(void) {
    if (!me_when_path[0]) cr_path(me_when_path, sizeof me_when_path, "native-menu-when.txt");
    struct stat st;
    if (stat(me_when_path, &st) != 0) {
        free(me_when_keys);
        me_when_keys = NULL;
        me_when_mask = 0;
        me_when_mtime = (struct timespec){0, 0};
        return;
    }
    if (st.st_mtim.tv_sec == me_when_mtime.tv_sec && st.st_mtim.tv_nsec == me_when_mtime.tv_nsec) return;
    FILE *f = fopen(me_when_path, "r");
    if (!f) return;
    me_when_mtime = st.st_mtim;
    size_t lines = 0;
    int c;
    while ((c = fgetc(f)) != EOF) lines += c == '\n';
    rewind(f);
    size_t slots = 64;
    while (slots < lines * 2) slots *= 2;
    uint64_t *keys = calloc(slots, sizeof *keys);
    if (!keys) {
        fclose(f);
        return;
    }
    char line[256];
    while (fgets(line, sizeof line, f)) {
        line[strcspn(line, "\r\n")] = 0;
        char *field[4] = {line, NULL, NULL, NULL};
        for (int k = 1; k < 4; k++) {
            char *tab = field[k - 1] ? strchr(field[k - 1], '\t') : NULL;
            if (!tab) break;
            *tab = 0;
            field[k] = tab + 1;
        }
        if (!field[3]) continue;
        int kind;
        for (kind = 0; kind < ME_KINDS && strcmp(field[2], ME_KIND[kind]); kind++) {}
        char *end;
        uint64_t id = strtoull(field[3], &end, 10);
        if (kind == ME_KINDS || !id || *end) continue;
        uint64_t key = me_when_key(kind, field[0], field[1], id);
        size_t i = (size_t)(key >> 7) & (slots - 1);
        while (keys[i] && keys[i] != key) i = (i + 1) & (slots - 1);
        keys[i] = key;
    }
    fclose(f);
    free(me_when_keys);
    me_when_keys = keys;
    me_when_mask = slots - 1;
}

static int me_when_listed(const struct me_entry *e, uint64_t id) {
    if (!me_when_keys || !id) return 0;
    uint64_t key = me_when_key(e->kind, e->plugin, e->action, id);
    for (size_t i = (size_t)(key >> 7) & me_when_mask; me_when_keys[i]; i = (i + 1) & me_when_mask)
        if (me_when_keys[i] == key) return 1;
    return 0;
}

static int me_same(const char *a, const char *b) { return a == b || (a && b && !strcmp(a, b)); }

// What a message's menu was opened on, for the last one built: the picture's address, the emoji (a
// server's own: its id) and the marked text. Phoenix builds an open menu again each frame, so that's
// the open one. UI thread only.
#define ME_TARGET 2048
static struct {
    uint64_t message;
    char text[3][ME_TARGET];      // ME_PICTURE and on; empty: not on one
} me_target;

static int me_in_message(int kind) { return kind >= ME_MESSAGE && kind <= ME_TEXT; }

static const char *me_target_of(int kind, uint64_t message) {
    if (kind < ME_PICTURE || kind > ME_TEXT || me_target.message != message) return "";
    return me_target.text[kind - ME_PICTURE];
}

// Is there a submenu of the same name about the picture the menu was opened on? Then the entry for the
// whole message stays away.
static int me_doubled(const struct me_entry *e, uint64_t message) {
    if (e->kind != ME_MESSAGE || !*me_target_of(ME_PICTURE, message)) return 0;
    for (size_t i = 0; i < me_n; i++)
        if (me_list[i].kind == ME_PICTURE && me_same(me_list[i].plugin, e->plugin) && me_same(me_list[i].group, e->label))
            return 1;
    return 0;
}

// Does entry e show for `id`? Call me_when_reload() first.
static int me_applies(const struct me_entry *e, uint64_t id) {
    if (!native_on(e->plugin) || (e->unless && native_on(e->unless))) return 0;
    if (e->manage && !me_manage) return 0;
    if (e->custom && !me_custom) return 0;
    if (me_doubled(e, id)) return 0;
    if (e->when == ME_WHEN_HIDE) return me_when_listed(e, id);
    if (e->when == ME_WHEN_SHOW) return !me_when_listed(e, id);
    return 1;
}

// How many entries of `kind` show for `id`, in the menu itself (top) or under "oncord". Re-reads both
// files if they changed.
static size_t me_count(int kind, uint64_t id, int top) {
    me_reload();
    me_when_reload();
    size_t n = 0;
    for (size_t i = 0; i < me_n; i++)
        n += me_list[i].kind == kind && me_list[i].top == top && me_applies(&me_list[i], id);
    return n;
}

// Keeps the n bytes at s, whole characters only.
__attribute__((unused)) static void me_target_set(int kind, const void *s, size_t n) {
    char *to = me_target.text[kind - ME_PICTURE];
    if (n >= ME_TARGET) {
        n = ME_TARGET - 1;
        while (n && (((const uint8_t *)s)[n] & 0xc0) == 0x80) n--;
    }
    memcpy(to, s, n);
    to[n] = 0;
}

// Clicks

// What a click needs, inside its handler's Rc (nothing in it needs dropping). `gate`: the API
// plugin's switch.
struct me_click {
    const char *plugin, *action, *gate;
    uint64_t a, b;
    int kind, picture;
};
struct me_rc {
    size_t strong, weak;
    struct me_click d;
};

static viewer_open_fn me_viewer;  // NULL: not on this build, so the proxy opens the picture another way
static viewer_map_fn me_viewer_map;

// Opens the entry's picture. The proxy answers its address itself (core/menus.py); the number at the end keeps
// Phoenix from showing an earlier one.
static void me_show_picture(const struct me_click *d, void *window, void *app) {
    static unsigned count;
    char url[256];
    snprintf(url, sizeof url, "https://cdn.discordapp.com/oncord/%s/%s/%s/%llu/%llu/%u.png", ME_KIND[d->kind],
        d->plugin, d->action, (unsigned long long)d->a, (unsigned long long)d->b, ++count);
    viewer_open(me_viewer, me_viewer_map, kept(url), "picture.png", 1280, 720, window, app);
}

// A menu's handlers are Fn(&mut Menu, &mut Window, &mut Context<Menu>); a Context starts with its &mut App.
static void me_clicked(struct me_click *d, void *menu, void *window, void **cx) {
    (void)menu;
    if (!native_on(d->gate) || !native_on(d->plugin)) return;
    if (d->picture && me_viewer) {
        me_show_picture(d, window, *cx);
        return;
    }
    FILE *f = fopen(requests_path, "a");   // the proxy runs the plugin's handler
    if (!f) return;
    if (d->kind == ME_MESSAGE)
        fprintf(f, "?%s\t%s\t%llu\t%llu\n", d->plugin, d->action, (unsigned long long)d->a, (unsigned long long)d->b);
    else if (me_in_message(d->kind)) {
        fprintf(f, "?%s\t%s\t%llu\t%llu\t%s\t", d->plugin, d->action, (unsigned long long)d->a,
            (unsigned long long)d->b, ME_KIND[d->kind]);
        for (const char *c = me_target_of(d->kind, d->b); *c; c++)   // one line, no tabs
            if ((uint8_t)*c < 0x20 || *c == 0x7f || *c == '%') fprintf(f, "%%%02x", (uint8_t)*c);
            else fprintf(f, "%c", *c);
        fprintf(f, "\n");
    } else
        fprintf(f, "?%s\t%s\t%llu\t%llu\t%s\n", d->plugin, d->action, (unsigned long long)d->a,
            (unsigned long long)d->b, ME_KIND[d->kind]);
    fclose(f);
    LOG("%s menu: %s %s on %llu/%llu\n", ME_KIND[d->kind], d->plugin, d->action,
        (unsigned long long)d->a, (unsigned long long)d->b);
}

// dyn Fn vtable: drop (none needed), size, align, call_once, call_mut, call
static const struct {
    void *drop;
    size_t size, align;
    void *call_once, *call_mut, *call;
} ME_VTABLE = {
    NULL,
    sizeof(struct me_click),
    _Alignof(struct me_click),
    (void *)me_clicked,
    (void *)me_clicked,
    (void *)me_clicked,
};

// A click handler's Rc, from Rust's allocator (Rust frees it). NULL: no memory.
static struct me_rc *me_rc_new(const char *plugin, const char *action, const char *gate, int kind,
    uint64_t a, uint64_t b) {
    struct me_rc *rc = ((alloc_fn)at(RUST_ALLOC))(sizeof *rc, _Alignof(struct me_rc));
    if (rc) *rc = (struct me_rc){1, 1, {plugin, action, gate, a, b, kind, 0}};
    return rc;
}

// MenuItem rows

#define ME_ITEM 0x220             // sizeof(MenuItem)
#define ME_PROPS_AT 0x20          // MenuItem::Action: its props
#define ME_PROPS_SIZE 0x1f0
#define ME_CLICK_AT 0x10          // the Rc<dyn Fn> click handler (data, vtable); the word before it is 0
#define ME_TAG_ACTION 2
#define ME_TAG_SEPARATOR 4
#define ME_ROW_MAX 0x500         // fits both row types

// That menu's constructors (from each plugin's own table).
struct me_item_fns {
    void *(*props)(void *out, const void *label, uint32_t a, uint32_t b);   // MenuItemProps::new
    void *(*with_id)(void *out, const void *item, const char *id, size_t len);
    void *(*with_icon)(void *out, const void *item, uint32_t icon);
    void (*grow)(void *vec);                                                // RawVec<MenuItem>::grow_one
};
struct me_vec {
    size_t cap;
    uint8_t *ptr;
    size_t len;
};

static void me_push(struct me_vec *v, const uint8_t *item, size_t size, void (*grow)(void *)) {
    if (v->len == v->cap) grow(v);
    if (v->len >= v->cap) return;   // couldn't grow (Rust aborts first, in practice)
    memcpy(v->ptr + v->len * size, item, size);
    v->len++;
}

static int me_line_at(const struct me_vec *v, size_t i, size_t size) {
    return *(const uint64_t *)(v->ptr + i * size) == ME_TAG_SEPARATOR;
}

// Moves the rows from `before` on up to place `to`, one by one
static void me_move(struct me_vec *v, size_t before, size_t to, size_t size) {
    static uint8_t row[ME_ROW_MAX];   // UI thread only
    if (size > sizeof row) return;
    for (; before < v->len && to < before; before++, to++) {
        memcpy(row, v->ptr + before * size, size);
        memmove(v->ptr + (to + 1) * size, v->ptr + to * size, (before - to) * size);
        memcpy(v->ptr + to * size, row, size);
    }
}

// Moves our rows, from `before` on (a line, then at least one more), up to below the menu's first group
static void me_raise(struct me_vec *v, size_t before, size_t size) {
    if (v->len < before + 2) return;   // a row didn't fit
    size_t to = 1;
    while (to < before && !me_line_at(v, to, size)) to++;
    me_move(v, before, to, size);
}

// Moves our rows, from `before` on, up to below Phoenix's "Search with Google". With marked text the
// menu starts with "Copy" and that, each a group of its own.
__attribute__((unused)) static void me_raise_search(struct me_vec *v, size_t before, size_t size) {
    size_t to = 1;
    while (to < before && !me_line_at(v, to, size)) to++;
    if (to + 2 < before && me_line_at(v, to + 2, size)) me_move(v, before, to + 2, size);
}

// Writes one entry into `out` as Phoenix's MenuItem::new makes an Action. 0: out of memory.
static int me_menu_item(uint8_t *out, const struct me_item_fns *f, const struct me_entry *e,
    const char *gate, uint64_t a, uint64_t b) {
    struct me_rc *rc = me_rc_new(e->plugin, e->action, gate, e->kind, a, b);
    if (!rc) return 0;
    rc->d.picture = e->picture;
    buf label, props, x, y;
    text(label, e->label);
    CALL_OUT(f->props, props, label, 0, 0);
    memset(x, 0, ME_ITEM);
    *(uint64_t *)x = ME_TAG_ACTION;
    ((void **)(x + ME_CLICK_AT))[0] = rc;
    ((const void **)(x + ME_CLICK_AT))[1] = &ME_VTABLE;
    memcpy(x + ME_PROPS_AT, props, ME_PROPS_SIZE);
    CALL_OUT(f->with_id, y, x, e->id, strlen(e->id));
    if (e->icon != 0xffff) {
        CALL_OUT(f->with_icon, x, y, e->icon);
        memcpy(out, x, ME_ITEM);
    } else {
        memcpy(out, y, ME_ITEM);
    }
    return 1;
}

// The "oncord" submenu

// MenuItem::Submenu, as Phoenix's constructor lays it out: tag 1; at +0x08 the Rc<dyn Fn() ->
// Vec<MenuItem>> that makes its rows (vtable +0x10), 2 at +0x18, the props at +0x30
#define ME_TAG_SUBMENU 1
#define ME_SUB_BUILDER_AT 0x08
#define ME_SUB_KIND_AT 0x18
#define ME_SUB_KIND 2
#define ME_SUB_PROPS_AT 0x30
#define ME_GROUP_LABEL "oncord"
#define ME_GROUP_ICON "PuzzlePiece"   // the icon of oncord's settings page
#define ME_VEC_EMPTY ((uint8_t *)16)  // an empty Vec's pointer (aligned, never freed)

struct me_sub {
    const struct me_item_fns *f;
    const char *gate;
    uint64_t a, b;
    int kind;
    const char *group;            // the entries of that group, or NULL: those under "oncord"
};
struct me_sub_rc {
    size_t strong, weak;
    struct me_sub d;
};

static uint64_t me_id_of(int kind, uint64_t a, uint64_t b) { return me_in_message(kind) || kind >= ME_BUTTON ? b : a; }

// Pushes `kind`'s entries of one level (top) and group that show for these ids onto v (items of `size`
// bytes, made by make()). Returns how many.
static size_t me_rows(struct me_vec *v, int kind, uint64_t a, uint64_t b, int top, const char *group,
    size_t size, void (*grow)(void *), int (*make)(uint8_t *out, const struct me_entry *e, const void *ctx), const void *ctx) {
    uint64_t id = me_id_of(kind, a, b);
    if (!me_count(kind, id, top)) return 0;
    static uint8_t item[ME_ROW_MAX] __attribute__((aligned(16)));   // UI thread only
    size_t n = 0;
    for (size_t i = 0; i < me_n; i++) {
        struct me_entry *e = &me_list[i];
        if (e->kind != kind || e->top != top || !me_same(e->group, group) || !me_applies(e, id)) continue;
        if (e->icon_name && e->icon == 0xffff && icon_list() && icon_list()[0])
            e->icon = icon_named(e->icon_name, 0xffff);
        if (size <= sizeof item && make(item, e, ctx)) {
            me_push(v, item, size, grow);
            n++;
        }
    }
    return n;
}

static int me_make_menu_item(uint8_t *out, const struct me_entry *e, const void *ctx) {
    const struct me_sub *d = ctx;
    return me_menu_item(out, d->f, e, d->gate, d->a, d->b);
}

// Makes the submenu's rows when it opens: call(&mut Vec<MenuItem> out, &self).
static void me_sub_build(struct me_vec *out, struct me_sub *d) {
    *out = (struct me_vec){0, ME_VEC_EMPTY, 0};
    if (!native_on(d->gate)) return;
    me_rows(out, d->kind, d->a, d->b, d->group != NULL, d->group, ME_ITEM, d->f->grow, me_make_menu_item, d);
}

#if NATIVE_MAC
// arm64 stubs for the menu hooks: Rust returns a big value through x8, where oncord's functions
// take `out` first. The hooked function may have no stack arguments.
//   ME_X8_STUB(name, target): x8 becomes the first argument and x0 .. x6 move up one, then a plain
//   branch, so the return address is the caller's (context_menu_api checks it).
//   ME_AROUND_STUB(name, before, after, orig): before(x0, x1, x2), Phoenix's own, then after(out).
//   orig is a trampoline stored with RAW(): a plain blr, no arm64e signature.
#define ME_X8_STUB(name, target) \
    __asm__(".text\n.p2align 2\n.private_extern _" #name "\n_" #name ":\n" \
            "    mov x7, x6\n    mov x6, x5\n    mov x5, x4\n    mov x4, x3\n" \
            "    mov x3, x2\n    mov x2, x1\n    mov x1, x0\n    mov x0, x8\n" \
            "    b _" #target "\n"); \
    void name(void)
#define ME_AROUND_STUB(name, before, after, orig) \
    __asm__(".text\n.p2align 2\n.private_extern _" #name "\n_" #name ":\n" \
            "    .cfi_startproc\n    stp x29, x30, [sp, #-0x60]!\n    mov x29, sp\n" \
            "    .cfi_def_cfa w29, 0x60\n    .cfi_offset w30, -0x58\n" \
            "    .cfi_offset w29, -0x60\n" \
            "    stp x0, x1, [sp, #0x10]\n    stp x2, x3, [sp, #0x20]\n" \
            "    stp x4, x5, [sp, #0x30]\n    stp x6, x7, [sp, #0x40]\n" \
            "    str x8, [sp, #0x50]\n    bl _" #before "\n" \
            "    ldp x0, x1, [sp, #0x10]\n    ldp x2, x3, [sp, #0x20]\n" \
            "    ldp x4, x5, [sp, #0x30]\n    ldp x6, x7, [sp, #0x40]\n" \
            "    ldr x8, [sp, #0x50]\n" \
            "    adrp x16, _" #orig "@PAGE\n    ldr x16, [x16, _" #orig "@PAGEOFF]\n" \
            "    blr x16\n    ldr x0, [sp, #0x50]\n    bl _" #after "\n" \
            "    ldp x29, x30, [sp], #0x60\n    ret\n    .cfi_endproc\n"); \
    void name(void)

// The submenu's rows: Phoenix asks with out in x8 and &self in x0.
__attribute__((used, visibility("hidden"))) void oncord_me_sub_build(struct me_vec *out, struct me_sub *d) {
    me_sub_build(out, d);
}
ME_X8_STUB(oncord_me_sub_stub, oncord_me_sub_build);
#define ME_SUB_CALL ((void *)oncord_me_sub_stub)
#else
#define ME_SUB_CALL ((void *)me_sub_build)
#endif

static const struct {
    void *drop;
    size_t size, align;
    void *call_once, *call_mut, *call;
} ME_SUB_VTABLE = {
    NULL,
    sizeof(struct me_sub),
    _Alignof(struct me_sub),
    ME_SUB_CALL,
    ME_SUB_CALL,
    ME_SUB_CALL,
};

// Writes a row with a submenu into `out`: "oncord" (group NULL), or a group's with its first entry's
// icon. 0 if no memory.
static int me_group_item(uint8_t *out, const struct me_item_fns *f, int kind, const char *gate, uint64_t a,
    uint64_t b, const char *group, uint16_t icon) {
    struct me_sub_rc *rc = ((alloc_fn)at(RUST_ALLOC))(sizeof *rc, _Alignof(struct me_sub_rc));
    if (!rc) return 0;
    *rc = (struct me_sub_rc){1, 1, {f, gate, a, b, kind, group}};
    static uint16_t ours = 0xffff;
    if (!group && ours == 0xffff && icon_list() && icon_list()[0]) ours = icon_named(ME_GROUP_ICON, 0xffff);
    if (!group) icon = ours;
    buf label, props, x, y;
    text(label, group ? group : ME_GROUP_LABEL);
    CALL_OUT(f->props, props, label, 0, 0);
    memset(x, 0, ME_ITEM);
    *(uint64_t *)x = ME_TAG_SUBMENU;
    ((void **)(x + ME_SUB_BUILDER_AT))[0] = rc;
    ((const void **)(x + ME_SUB_BUILDER_AT))[1] = &ME_SUB_VTABLE;
    *(uint64_t *)(x + ME_SUB_KIND_AT) = ME_SUB_KIND;
    memcpy(x + ME_SUB_PROPS_AT, props, ME_PROPS_SIZE);
    char id[80];
    int n = snprintf(id, sizeof id, group ? "oncord-menu-%.60s" : "oncord-menu", group);
    const char *kept_id = keep(id);
    CALL_OUT(f->with_id, y, x, kept_id, (size_t)n);
    if (icon != 0xffff) {
        CALL_OUT(f->with_icon, x, y, icon);
        memcpy(out, x, ME_ITEM);
    } else {
        memcpy(out, y, ME_ITEM);
    }
    return 1;
}

// Adds a row for each entry of `kind` that belongs in the menu itself. A group's entries share one row
// with a submenu, where the first of them is. Returns how many rows.
static size_t me_top_rows(struct me_vec *v, const struct me_item_fns *f, int kind, const char *gate, uint64_t a,
    uint64_t b) {
    uint64_t id = me_id_of(kind, a, b);
    if (!me_count(kind, id, 1)) return 0;
    struct me_sub d = {f, gate, a, b, kind, NULL};
    size_t n = 0;
    for (size_t i = 0; i < me_n; i++) {
        struct me_entry *e = &me_list[i];
        if (e->kind != kind || !e->top || !me_applies(e, id)) continue;
        int again = 0;
        for (size_t k = 0; k < i && e->group && !again; k++)
            again = me_list[k].kind == kind && me_same(me_list[k].group, e->group) && me_applies(&me_list[k], id);
        if (again) continue;
        if (e->icon_name && e->icon == 0xffff && icon_list() && icon_list()[0])
            e->icon = icon_named(e->icon_name, 0xffff);
        buf item;
        if (e->group ? me_group_item(item, f, kind, gate, a, b, e->group, e->icon)
                     : me_make_menu_item(item, e, &d)) {
            me_push(v, item, ME_ITEM, f->grow);
            n++;
        }
    }
    return n;
}

// Call after Phoenix built a menu of `kind` (its rows in `v`): adds a line, the entries that belong in
// the menu itself and the "oncord" row, if there are any and the menu isn't empty. a, b: what clicks
// hand the plugin.
static void me_add_menu_items(struct me_vec *v, const struct me_item_fns *f, int kind, const char *gate,
    uint64_t a, uint64_t b) {
    if (!v || !v->len || !native_on(gate)) return;
    uint64_t id = me_id_of(kind, a, b);
    size_t under = me_count(kind, id, 0);
    if (!under && !me_count(kind, id, 1)) return;
    buf line, item;
    memset(line, 0, ME_ITEM);
    *(uint64_t *)line = ME_TAG_SEPARATOR;
    size_t before = v->len;
    me_push(v, line, ME_ITEM, f->grow);
    me_top_rows(v, f, kind, gate, a, b);
    if (under && me_group_item(item, f, kind, gate, a, b, NULL, 0xffff)) me_push(v, item, ME_ITEM, f->grow);
    if (v->len == before + 1) v->len--;   // no memory for a row
    me_raise(v, before, ME_ITEM);
}

// The rows about what a message's menu was opened on (me_target). Phoenix's own about a picture or an
// emoji are the menu's last ones, and ours go below them. Call before me_add_menu_items().
__attribute__((unused)) static void me_add_target_items(struct me_vec *v, const struct me_item_fns *f,
    const char *gate, uint64_t channel, uint64_t message) {
    if (!v || !v->len || !native_on(gate)) return;
    size_t before = v->len;
    if (*me_target_of(ME_TEXT, message) && me_top_rows(v, f, ME_TEXT, gate, channel, message))
        me_raise_search(v, before, ME_ITEM);
    if (*me_target_of(ME_PICTURE, message)) me_top_rows(v, f, ME_PICTURE, gate, channel, message);
    if (*me_target_of(ME_EMOJI, message)) me_top_rows(v, f, ME_EMOJI, gate, channel, message);
}

#endif
