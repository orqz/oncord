// SPDX-License-Identifier: GPL-3.0-or-later
// ContextMenuAPI: adds the plugins' entries to the right-click menu of a person, a server, a role
// and a group chat (menu_entries.h). Addresses and layouts: native.addr.h.

// Person   CM_USER gets the person's and server's ids. CM_ROWS is shared by several menus, so rows
//          go in only when the return address is one of the person menu's calls.
// Server   the rows are another type, with a string id. CM_SROWS adds the "oncord-menu" row,
//          CM_SSUB gives a submenu's rows by id, CM_SELECT a row's click handler. Ours are
//          "oncord-<slot>".
// Role     CM_RMENU for a mention; CM_RPROFILE and CM_RDEPLOY for one in a profile (server 0:
//          unknown)
// Group    CM_GMENU, whose argument is the channel's id

#include "../../preload/native/menu_entries.h"
#include "native.addr.h"

#define CM_NAME "ContextMenuAPI"
#define CM_SITEM 0x4b0            // a server menu row
#define CM_SSEPARATOR 4           // its first word for a separator
#define CM_ID_PREFIX "oncord-"    // our server rows' ids: "oncord-<slot>"
#define CM_GROUP_ID "oncord-menu" // the "oncord" row's
#define CM_ROW_ID 0x1a0           // a row's id (CM_SNEW writes it)
#define CM_SUBMENU_AT 0x4a4       // a row's submenu flag (draws the arrow, opens CM_SSUB's rows)
#define CM_STAY_AT 0x49f          // the other byte Phoenix's submenu rows set

static const struct native_build *cm_b;
static struct me_item_fns cm_fns;
static uintptr_t cm_user_sites[2], cm_server_sites[2];

// ---------------------------------------------------------------- the person's menu

// Whose menu is being built, 0 when none. UI thread only, one at a time.
static uint64_t cm_user, cm_guild;

// Hooks the macOS stubs branch to by name.
#define CM_HOOK static __attribute__((used))

typedef void *(*cm_user_fn)(void *out, uint64_t user, uint64_t has_guild, uint64_t guild, void *input, void *cx,
    void *vtable);
static cm_user_fn cm_orig_user;

#if !NATIVE_MAC   // macOS: oncord_cm_user_stub at the end
static void *cm_user_entry(void *out, uint64_t user, uint64_t has_guild, uint64_t guild, void *input, void *cx,
    void *vtable) {
    uint64_t was_user = cm_user, was_guild = cm_guild;
    cm_user = user;
    cm_guild = (has_guild & 1) ? guild : 0;
    void *r = cm_orig_user(out, user, has_guild, guild, input, cx, vtable);
    cm_user = was_user;
    cm_guild = was_guild;
    return r;
}
#endif

typedef void *(*cm_rows_fn)(void *out, void *items);
static cm_rows_fn cm_orig_rows, cm_orig_srows;

static int cm_from(const uintptr_t *sites, uintptr_t ret) {
    return ret && (ret == sites[0] || ret == sites[1]);
}

CM_HOOK void *cm_rows(void *out, void *items) {
    uintptr_t ret = (uintptr_t)__builtin_return_address(0);
    if (cm_user && items && cm_from(cm_user_sites, ret))
        me_add_menu_items((struct me_vec *)items, &cm_fns, ME_USER, CM_NAME, cm_user, cm_guild);
    return CALL_OUT(cm_orig_rows, out, items);
}

// ---------------------------------------------------------------- the server's menu

typedef void *(*cm_snew_fn)(void *out, const char *id, size_t len, const void *label);

// The server whose menu is being built, and the last one built: a submenu opens after that.
static uint64_t cm_sguild, cm_last_sguild;

typedef void *(*cm_sbuild_fn)(void *out, void *a, uint64_t guild, uint64_t flag, void *e);
static cm_sbuild_fn cm_orig_sbuild;

CM_HOOK void *cm_sbuild(void *out, void *a, uint64_t guild, uint64_t flag, void *e) {
    uint64_t was = cm_sguild;
    cm_sguild = cm_last_sguild = guild;
    void *r = CALL_OUT(cm_orig_sbuild, out, a, guild, flag, e);
    cm_sguild = was;
    return r;
}

static int cm_server_row(uint8_t *row, const struct me_entry *e, const void *ctx) {
    (void)ctx;
    char id[24];
    snprintf(id, sizeof id, CM_ID_PREFIX "%d", e->slot);
    buf label;
    text(label, e->label);
    CALL_OUT((cm_snew_fn)NATIVE_AT(cm_b, CM_SNEW), row, id, strlen(id), label);
    return 1;
}

// The place of the row with this id, or v->len. A short id is inline: a length byte, then the text.
static size_t cm_find_row(const struct me_vec *v, const char *id) {
    size_t n = strlen(id);
    for (size_t i = 0; i < v->len && n < 24; i++) {
        const uint8_t *row = v->ptr + i * CM_SITEM;
        if (*(const uint64_t *)row != CM_SSEPARATOR && row[CM_ROW_ID] == n && !memcmp(row + CM_ROW_ID + 1, id, n))
            return i;
    }
    return v->len;
}

// Entries that go below one of Phoenix's rows, where the menu has it; else they're under "oncord".
static void cm_add_beside(struct me_vec *v, void (*grow)(void *)) {
    me_reload();
    me_when_reload();
    for (size_t i = 0; i < me_n; i++) {
        struct me_entry *e = &me_list[i];
        if (e->kind != ME_SERVER || !e->by) continue;
        size_t at = cm_find_row(v, e->by), before = v->len;
        e->top = at < before ? 2 : 0;
        static uint8_t row[CM_SITEM] __attribute__((aligned(16)));   // UI thread only
        if (!e->top || !me_applies(e, cm_sguild) || !cm_server_row(row, e, NULL)) continue;
        me_push(v, row, CM_SITEM, grow);
        me_move(v, before, at + 1, CM_SITEM);
    }
}

// Only when at least one entry shows for this server. No groups here.
static void cm_add_server_rows(struct me_vec *v) {
    if (!v || !v->len || !cm_sguild || !native_on(CM_NAME)) return;
    void (*grow)(void *) = (void (*)(void *))NATIVE_AT(cm_b, CM_SGROW);
    me_manage = cm_find_row(v, "guild-settings") < v->len;
    cm_add_beside(v, grow);
    size_t under = me_count(ME_SERVER, cm_sguild, 0);
    if (!under && !me_count(ME_SERVER, cm_sguild, 1)) return;
    static uint8_t row[CM_SITEM] __attribute__((aligned(16)));   // UI thread only
    size_t before = v->len;
    memset(row, 0, sizeof row);
    *(uint64_t *)row = CM_SSEPARATOR;
    me_push(v, row, CM_SITEM, grow);
    me_rows(v, ME_SERVER, cm_sguild, 0, 1, NULL, CM_SITEM, grow, cm_server_row, NULL);
    if (under) {
        buf label;
        text(label, ME_GROUP_LABEL);
        CALL_OUT((cm_snew_fn)NATIVE_AT(cm_b, CM_SNEW), row, CM_GROUP_ID, sizeof CM_GROUP_ID - 1, label);
        row[CM_SUBMENU_AT] = 1;   // as Phoenix's "Mute Server" row: an arrow, and a submenu
        row[CM_STAY_AT] = 1;
        me_push(v, row, CM_SITEM, grow);
    }
    me_raise(v, before, CM_SITEM);
}

CM_HOOK void *cm_srows(void *out, void *items) {
    uintptr_t ret = (uintptr_t)__builtin_return_address(0);
    if (items && cm_from(cm_server_sites, ret)) cm_add_server_rows((struct me_vec *)items);
    return CALL_OUT(cm_orig_srows, out, items);
}

typedef void *(*cm_ssub_fn)(void *out, void *self, void *x, const char *id, size_t len);
static cm_ssub_fn cm_orig_ssub;

CM_HOOK void *cm_ssub(void *out, void *self, void *x, const char *id, size_t len) {
    if (id && len == sizeof CM_GROUP_ID - 1 && !memcmp(id, CM_GROUP_ID, len)) {
        struct me_vec *v = out;
        *v = (struct me_vec){0, ME_VEC_EMPTY, 0};
        if (native_on(CM_NAME) && cm_last_sguild)
            me_rows(v, ME_SERVER, cm_last_sguild, 0, 0, NULL, CM_SITEM, (void (*)(void *))NATIVE_AT(cm_b, CM_SGROW),
                cm_server_row, NULL);
        return out;
    }
    return CALL_OUT(cm_orig_ssub, out, self, x, id, len);
}

// The slot in one of our rows' ids, or -1. An id this short is inline: a length byte, then the
// text.
static int cm_our_slot(const uint8_t *id) {
    size_t n = sizeof CM_ID_PREFIX - 1;
    if (!id || id[0] <= n || id[0] >= 24 || memcmp(id + 1, CM_ID_PREFIX, n)) return -1;
    int slot = 0;
    for (size_t i = 1 + n; i < 1u + id[0]; i++) {
        if (id[i] < '0' || id[i] > '9' || slot > 1000) return -1;
        slot = slot * 10 + (id[i] - '0');
    }
    return slot < me_nslots && me_slots[slot].kind == ME_SERVER ? slot : -1;
}

typedef void *(*cm_select_fn)(void *out, const uint64_t *guild, const uint8_t *id);
static cm_select_fn cm_orig_select;

CM_HOOK void *cm_select(void *out, const uint64_t *guild, const uint8_t *id) {
    int slot = cm_our_slot(id);
    if (slot >= 0) {
        uint64_t g = guild ? *guild : 0;
        struct me_rc *rc = g ? me_rc_new(me_slots[slot].plugin, me_slots[slot].action, CM_NAME, ME_SERVER, g, 0)
                             : NULL;
        if (rc) {
            ((uint64_t *)out)[0] = 0;   // an action, with its handler
            ((void **)out)[1] = rc;
            ((const void **)out)[2] = &ME_VTABLE;
            return out;
        }
    }
    return CALL_OUT(cm_orig_select, out, guild, id);
}

// ---------------------------------------------------------------- the role's menu

// A role mention's menu: our rows go in the Vec Phoenix's builder made.
typedef void *(*cm_rmenu_fn)(void *out, uint64_t has_guild, uint64_t guild, uint64_t role, void *e, void *f,
    void *g);
static cm_rmenu_fn cm_orig_rmenu;

static void cm_add_role_rows(struct me_vec *v, uint64_t role, uint64_t guild) {
    if (v && role && v->cap <= ((size_t)1 << 48))   // None is a first word of -1
        me_add_menu_items(v, &cm_fns, ME_ROLE, CM_NAME, role, guild);
}

#if NATIVE_MAC
// out comes in x8 and the six others in x0 .. x5; the stub is at the end of this file.
void oncord_cm_rmenu_stub(void);
__attribute__((used, visibility("hidden"))) void *oncord_cm_orig_rmenu;
#define CM_RMENU_DETOUR ((void *)oncord_cm_rmenu_stub)
#else
static void *cm_rmenu(void *out, uint64_t has_guild, uint64_t guild, uint64_t role, void *e, void *f, void *g) {
    void *r = cm_orig_rmenu(out, has_guild, guild, role, e, f, g);
    cm_add_role_rows((struct me_vec *)out, role, (has_guild & 1) ? guild : 0);
    return r;
}
#define CM_RMENU_DETOUR ((void *)cm_rmenu)
#endif

// A role in a profile: the closure that makes the menu takes the role's id out of its Option, so
// read it first. The rows go in when it passes its Vec to the shared deploy.
static uint64_t cm_prole;
static uintptr_t cm_rprofile_site;

typedef void *(*cm_rprofile_fn)(void *self, void *a, void *b, void *c);
static cm_rprofile_fn cm_orig_rprofile;

static void *cm_rprofile(void *self, void *a, void *b, void *c) {
    uint64_t was = cm_prole;
    void **opt = self ? *(void ***)self : NULL;   // &Option<&u64>
    const uint64_t *id = opt ? (const uint64_t *)opt[0] : NULL;
    cm_prole = id ? *id : 0;
    void *r = cm_orig_rprofile(self, a, b, c);
    cm_prole = was;
    return r;
}

#if NATIVE_WINDOWS
typedef void *(*cm_rdeploy_fn)(void *cx, void *title, float x, float y, void *vec, void *e);
static cm_rdeploy_fn cm_orig_rdeploy;

static void *cm_rdeploy(void *cx, void *title, float x, float y, void *vec, void *e) {
    if (cm_prole && (uintptr_t)__builtin_return_address(0) == cm_rprofile_site)
        cm_add_role_rows((struct me_vec *)vec, cm_prole, 0);
    return cm_orig_rdeploy(cx, title, x, y, vec, e);
}
#else
typedef void *(*cm_rdeploy_fn)(void *cx, void *title, void *vec, void *e, float x, float y);
static cm_rdeploy_fn cm_orig_rdeploy;

static void *cm_rdeploy(void *cx, void *title, void *vec, void *e, float x, float y) {
    if (cm_prole && (uintptr_t)__builtin_return_address(0) == cm_rprofile_site)
        cm_add_role_rows((struct me_vec *)vec, cm_prole, 0);
    return cm_orig_rdeploy(cx, title, vec, e, x, y);
}
#endif

static void cm_install_roles(const struct native_build *b) {
    if (!b->fn[CM_RMENU].addr || !b->fn[CM_RDEPLOY].addr || !b->data[CMD_RPROFILE_SITE].addr) return;   // not on this OS
    cm_rprofile_site = base + b->data[CMD_RPROFILE_SITE].addr + b->data[CMD_RPROFILE_SITE].len;
    cm_orig_rmenu = (cm_rmenu_fn)native_hook(b, CM_RMENU, CM_RMENU_DETOUR);
#if NATIVE_MAC
    oncord_cm_orig_rmenu = RAW(cm_orig_rmenu);   // the stub calls it with a plain blr
#endif
    cm_orig_rdeploy = (cm_rdeploy_fn)native_hook(b, CM_RDEPLOY, (void *)cm_rdeploy);
    if (cm_orig_rdeploy) cm_orig_rprofile = (cm_rprofile_fn)native_hook(b, CM_RPROFILE, (void *)cm_rprofile);
    if (!cm_orig_rmenu) fprintf(stderr, "[oncord] " CM_NAME ": couldn't hook the role mention menu\n");
    if (!cm_orig_rprofile) fprintf(stderr, "[oncord] " CM_NAME ": couldn't hook the profile role menu\n");
    if (cm_orig_rmenu && cm_orig_rprofile) LOG(CM_NAME ": hooked the role menus\n");
}

// ---------------------------------------------------------------- the group chat's menu

typedef void *(*cm_gmenu_fn)(void *out, uint64_t channel, void *cx);
static cm_gmenu_fn cm_orig_gmenu;

// out is a plain Vec, empty for a channel Phoenix has no menu for.
CM_HOOK void *cm_gmenu(void *out, uint64_t channel, void *cx) {
    void *r = CALL_OUT(cm_orig_gmenu, out, channel, cx);
    if (channel) me_add_menu_items((struct me_vec *)out, &cm_fns, ME_GROUP, CM_NAME, channel, 0);
    return r;
}

// ---------------------------------------------------------------- macOS stubs

#if NATIVE_MAC
// Every hooked function here returns through x8. The stubs branch, so the C functions see Phoenix's
// return address (cm_rows and cm_srows check it). CM_USER takes one argument more than CALL_OUT
// hands on, so it's wrapped instead: the ids are set before it runs and restored after.
#define CM_DEPTH 4
static uint64_t cm_was[CM_DEPTH][2];
static int cm_depth;
__attribute__((used, visibility("hidden"))) void *oncord_cm_orig_user;
__attribute__((used, visibility("hidden"))) void oncord_cm_user_before(uint64_t user, uint64_t has_guild,
    uint64_t guild) {
    if (cm_depth < CM_DEPTH) {
        cm_was[cm_depth][0] = cm_user;
        cm_was[cm_depth][1] = cm_guild;
    }
    cm_depth++;
    cm_user = user;
    cm_guild = (has_guild & 1) ? guild : 0;
}
__attribute__((used, visibility("hidden"))) void oncord_cm_user_after(void *out) {
    (void)out;
    if (cm_depth > 0) cm_depth--;
    if (cm_depth < CM_DEPTH) {
        cm_user = cm_was[cm_depth][0];
        cm_guild = cm_was[cm_depth][1];
    } else cm_user = cm_guild = 0;
}
ME_AROUND_STUB(oncord_cm_user_stub, oncord_cm_user_before, oncord_cm_user_after, oncord_cm_orig_user);

// CM_RMENU, wrapped the same way; cm_rwas keeps nested builds apart.
static uint64_t cm_rwas[CM_DEPTH][2];
static int cm_rdepth;
__attribute__((used, visibility("hidden"))) void oncord_cm_rmenu_before(uint64_t has_guild, uint64_t guild,
    uint64_t role) {
    if (cm_rdepth < CM_DEPTH) {
        cm_rwas[cm_rdepth][0] = role;
        cm_rwas[cm_rdepth][1] = (has_guild & 1) ? guild : 0;
    }
    cm_rdepth++;
}
__attribute__((used, visibility("hidden"))) void oncord_cm_rmenu_after(void *out) {
    if (cm_rdepth > 0) cm_rdepth--;
    if (cm_rdepth < CM_DEPTH) cm_add_role_rows((struct me_vec *)out, cm_rwas[cm_rdepth][0], cm_rwas[cm_rdepth][1]);
}
ME_AROUND_STUB(oncord_cm_rmenu_stub, oncord_cm_rmenu_before, oncord_cm_rmenu_after, oncord_cm_orig_rmenu);
ME_X8_STUB(oncord_cm_rows_stub, cm_rows);
ME_X8_STUB(oncord_cm_srows_stub, cm_srows);
ME_X8_STUB(oncord_cm_sbuild_stub, cm_sbuild);
ME_X8_STUB(oncord_cm_ssub_stub, cm_ssub);
ME_X8_STUB(oncord_cm_select_stub, cm_select);
ME_X8_STUB(oncord_cm_gmenu_stub, cm_gmenu);
#define CM_D(name) ((void *)oncord_cm_##name##_stub)
#else
#define CM_D(name) ((void *)cm_##name)
#endif

// ---------------------------------------------------------------- install

static void cm_install(const struct native_build *b) {
    cm_b = b;
    cm_fns.props = (void *)NATIVE_AT(b, CM_PROPS);
    cm_fns.with_id = (void *)NATIVE_AT(b, CM_WITH_ID);
    cm_fns.with_icon = (void *)NATIVE_AT(b, CM_WITH_ICON);
    cm_fns.grow = (void *)NATIVE_AT(b, CM_GROW);
    // return addresses: right after each call instruction
    cm_user_sites[0] = base + b->data[CMD_USER_SITE].addr + b->data[CMD_USER_SITE].len;
    cm_user_sites[1] = base + b->data[CMD_DM_SITE].addr + b->data[CMD_DM_SITE].len;
    cm_server_sites[0] = base + b->data[CMD_SERVER_SITE].addr + b->data[CMD_SERVER_SITE].len;
    if (b->data[CMD_SERVER_SITE2].addr)
        cm_server_sites[1] = base + b->data[CMD_SERVER_SITE2].addr + b->data[CMD_SERVER_SITE2].len;

    cm_orig_rows = (cm_rows_fn)native_hook(b, CM_ROWS, CM_D(rows));
#if NATIVE_MAC
    if (cm_orig_rows) oncord_cm_orig_user = RAW(cm_orig_user = (cm_user_fn)native_hook(b, CM_USER, CM_D(user)));
#else
    if (cm_orig_rows) cm_orig_user = (cm_user_fn)native_hook(b, CM_USER, (void *)cm_user_entry);
#endif
    if (!cm_orig_rows || !cm_orig_user) fprintf(stderr, "[oncord] " CM_NAME ": couldn't hook the person menu\n");
    else LOG(CM_NAME ": hooked the person menu\n");

    cm_orig_select = (cm_select_fn)native_hook(b, CM_SELECT, CM_D(select));
    if (cm_orig_select) cm_orig_ssub = (cm_ssub_fn)native_hook(b, CM_SSUB, CM_D(ssub));
    if (cm_orig_ssub) cm_orig_sbuild = (cm_sbuild_fn)native_hook(b, CM_SBUILD, CM_D(sbuild));
    if (cm_orig_sbuild) cm_orig_srows = (cm_rows_fn)native_hook(b, CM_SROWS, CM_D(srows));
    if (!cm_orig_select || !cm_orig_srows) fprintf(stderr, "[oncord] " CM_NAME ": couldn't hook the server menu\n");
    else LOG(CM_NAME ": hooked the server menu\n");

    cm_install_roles(b);

    if (b->fn[CM_VIEWER].addr && b->fn[CM_VIEWER_MAP].addr) {
        me_viewer = (viewer_open_fn)NATIVE_AT(b, CM_VIEWER);
        me_viewer_map = (viewer_map_fn)NATIVE_AT(b, CM_VIEWER_MAP);
    }

    if (b->fn[CM_GMENU].addr) {
        cm_orig_gmenu = (cm_gmenu_fn)native_hook(b, CM_GMENU, CM_D(gmenu));
        if (!cm_orig_gmenu) fprintf(stderr, "[oncord] " CM_NAME ": couldn't hook the group chat menu\n");
        else LOG(CM_NAME ": hooked the group chat menu\n");
    }
}

NATIVE_PLUGIN(context_menu_api, "ContextMenuAPI", CM_BUILDS, CM_NFN, CMD_NDATA, cm_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&context_menu_api)
