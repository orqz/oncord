// SPDX-License-Identifier: GPL-3.0-or-later
// ForceOwnerCrown: the server owner's crown in the member list, on large servers too.

// The four row builders are hooked to set the "owns the server" byte of the row's props. Owners
// come from native-owner-crown.txt ("server id<TAB>owner id"). The list keeps the rows it made, so
// a tick has the rows of the old and the new owner made again.

#include "../../preload/native/chat_rows.h"
#include "../../preload/native/member_list.h"
#include "../../preload/native/redraw.h"
#include "native.addr.h"

// The owner byte's offset in each row's props, in FC_ROW order (native.addr.h)
static const uint16_t FC_OWNER_AT[FC_ROWS] = {
#if NATIVE_LINUX
    0x28e,
    0x29e,
    0x29e,
    0x29e,
#elif NATIVE_WINDOWS
    0x29e,
    0x29e,
    0x28e,
    0x29e,
#else
    0x29e,
    0x29e,
    0x28e,
    0x29e,
#endif
};

#define FC_LIST_ROW (NATIVE_LINUX ? 2 : 0)   // the member list's own builders are this one and the next
#define FC_USER_BEFORE 0x2e    // the user id, this far before the owner byte

static struct cr_table *fc_file;
static void *fc_orig[FC_ROWS];

// What a list keeps about its rows: a key each (here the user's id), and a number that changes when
// the row must be made again
struct fc_rev {
    uint64_t key, rev;
};
struct fc_revs {
    size_t cap;
    const struct fc_rev *rows;
    size_t count;
};
typedef struct fc_revs *(*fc_revs_fn)(const uint32_t *view, void *app);
typedef void (*fc_touch_fn)(void *list, const uint64_t *rows, size_t count);
static fc_revs_fn fc_orig_revs;
static fc_touch_fn fc_touch;

// The member list drawn last, its rows' owner, and whose rows to make again. UI thread only.
static struct {
    void *app;
    uint32_t id[2];
    uint64_t server, owner, again[2];
} fc_list;

// Set the owner byte of `props` (row i's layout) if owner_of(server) (0: not known) is its member
static void fc_mark(uint8_t *props, unsigned at, uint64_t (*owner_of)(uint64_t)) {
    uint64_t tag, server, user;
    if (!props || at < FC_USER_BEFORE) return;
    memcpy(&tag, props, 8);
    memcpy(&server, props + 8, 8);
    memcpy(&user, props + at - FC_USER_BEFORE, 8);
    if (tag != 1 || !server || !user || props[at]) return;
    uint64_t owner = owner_of(server);
    if (owner && owner == user) props[at] = 1;
}

static uint64_t fc_owner_of(uint64_t server) {
    const char *s = cr_get(fc_file, server);
    if (!s) return 0;
    uint64_t v = 0;
    for (; *s >= '0' && *s <= '9'; s++) v = v * 10 + (uint64_t)(*s - '0');
    return *s ? 0 : v;
}

static uint64_t fc_owner_now(uint64_t server) { return native_on("ForceOwnerCrown") ? fc_owner_of(server) : 0; }

static void fc_before(int i, uint8_t *props) {
    if ((i == FC_LIST_ROW || i == FC_LIST_ROW + 1) && props) {
        uint64_t server[2];   // an Option: 1, the id
        memcpy(server, props, sizeof server);
        if (server[0] == 1 && server[1] != fc_list.server) {
            fc_list.server = server[1];
            fc_list.owner = fc_owner_now(server[1]);
            fc_list.again[0] = fc_list.again[1] = 0;
        }
    }
    fc_mark(props, FC_OWNER_AT[i], fc_owner_now);
}

// Asked for by the list before it draws.
static struct fc_revs *fc_list_revs(const uint32_t *view, void *app) {
    rd_start();
    struct fc_revs *revs = fc_orig_revs(view, app);
    fc_list.app = app;
    fc_list.id[0] = view[0];
    fc_list.id[1] = view[1];
    if (!revs || !(fc_list.again[0] | fc_list.again[1])) return revs;
    for (uint64_t i = 0; i < revs->count; i++) {
        uint64_t user = revs->rows[i].key;
        if (user && (user == fc_list.again[0] || user == fc_list.again[1]))
            fc_touch((uint8_t *)revs - FC_TOUCH_REVS, &i, 1);
    }
    fc_list.again[0] = fc_list.again[1] = 0;
    return revs;
}

static void fc_tick(void) {
    if (!fc_list.app || !fc_list.server) return;
    cr_reload(fc_file);
    uint64_t owner = fc_owner_now(fc_list.server);
    if (owner == fc_list.owner) return;
    fc_list.again[0] = fc_list.owner;
    fc_list.again[1] = owner;
    fc_list.owner = owner;
    rd_notify(fc_list.app, fc_list.id[0], fc_list.id[1]);
}

#if NATIVE_MAC
// arm64: out in x8, the props in x0. Each stub calls fc_before(i, props) with every argument
// register and x8 saved, then jumps to the trampoline, so stack arguments stay in place.
__attribute__((used, visibility("hidden"))) void oncord_fc_before(int i, uint8_t *props) { fc_before(i, props); }
__attribute__((used, visibility("hidden"))) void *oncord_fc_orig[FC_ROWS];
#define FC_STUB(n) \
    ".p2align 2\n" \
    ".private_extern _oncord_fc_stub" #n "\n" \
    "_oncord_fc_stub" #n ":\n" \
    "    .cfi_startproc\n" \
    "    stp x29, x30, [sp, #-0x60]!\n" \
    "    mov x29, sp\n" \
    "    .cfi_def_cfa w29, 0x60\n" \
    "    .cfi_offset w30, -0x58\n" \
    "    .cfi_offset w29, -0x60\n" \
    "    stp x0, x1, [sp, #0x10]\n" \
    "    stp x2, x3, [sp, #0x20]\n" \
    "    stp x4, x5, [sp, #0x30]\n" \
    "    stp x6, x7, [sp, #0x40]\n" \
    "    str x8, [sp, #0x50]\n" \
    "    mov x1, x0\n" \
    "    mov w0, #" #n "\n" \
    "    bl _oncord_fc_before\n" \
    "    ldp x0, x1, [sp, #0x10]\n" \
    "    ldp x2, x3, [sp, #0x20]\n" \
    "    ldp x4, x5, [sp, #0x30]\n" \
    "    ldp x6, x7, [sp, #0x40]\n" \
    "    ldr x8, [sp, #0x50]\n" \
    "    ldp x29, x30, [sp], #0x60\n" \
    "    adrp x16, _oncord_fc_orig@PAGE\n" \
    "    add x16, x16, _oncord_fc_orig@PAGEOFF\n" \
    "    ldr x16, [x16, #" #n " * 8]\n" \
    "    br x16\n" \
    "    .cfi_endproc\n"
__asm__(".text\n" FC_STUB(0) FC_STUB(1) FC_STUB(2) FC_STUB(3));
void oncord_fc_stub0(void), oncord_fc_stub1(void), oncord_fc_stub2(void), oncord_fc_stub3(void);
static void *const fc_detour[FC_ROWS] = {(void *)oncord_fc_stub0, (void *)oncord_fc_stub1,
    (void *)oncord_fc_stub2, (void *)oncord_fc_stub3};
#else
// x86-64: out first, the props second (Linux rsi, Windows rdx). Twelve words are handed on, more
// than the builders take.
#define FC_ARGS uintptr_t a, uintptr_t b, uintptr_t c, uintptr_t d, uintptr_t e, uintptr_t f, \
                uintptr_t g, uintptr_t h, uintptr_t i, uintptr_t j, uintptr_t k, uintptr_t l
typedef void *(*fc_row_fn)(FC_ARGS);
#define FC_DETOUR(n) \
    static void *fc_row##n(FC_ARGS) { \
        fc_before(n, (uint8_t *)b); \
        return ((fc_row_fn)fc_orig[n])(a, b, c, d, e, f, g, h, i, j, k, l); \
    }
FC_DETOUR(0)
FC_DETOUR(1)
FC_DETOUR(2)
FC_DETOUR(3)
static void *const fc_detour[FC_ROWS] = {(void *)fc_row0, (void *)fc_row1, (void *)fc_row2, (void *)fc_row3};
#endif

static void fc_before_listed(int k, uint8_t *props) { fc_before(FC_LIST_ROW + k, props); }

static void fc_install(const struct native_build *b) {
    fc_file = cr_table("native-owner-crown.txt");
    int n = 0;
    for (int i = 0; i < FC_ROWS; i++) {
        int k = i - FC_LIST_ROW;
        if ((k == 0 || k == 1) && ml_orig_row[k]) {   // member_list.h has these two, if its plugins fit: they go in first
            ml_before_row = fc_before_listed;
            n++;
            continue;
        }
        fc_orig[i] = native_hook(b, i, fc_detour[i]);
#if NATIVE_MAC
        oncord_fc_orig[i] = RAW(fc_orig[i]);   // the stub jumps there with a plain br
#endif
        n += fc_orig[i] != NULL;
    }
    LOG("ForceOwnerCrown: hooked %d of %d member row builders\n", n, FC_ROWS);
    if (n < FC_ROWS) fprintf(stderr, "[oncord] ForceOwnerCrown: hooked %d of %d member row builders\n", n, FC_ROWS);
    if (!n || !fits(B, APP_NOTIFY)) return;
    fc_touch = (fc_touch_fn)NATIVE_AT(b, FC_TOUCH);
    fc_orig_revs = (fc_revs_fn)native_hook(b, FC_REVS, (void *)fc_list_revs);
    if (!fc_orig_revs) return;   // then a crown shows once the list is made anew
    rd_set_notify(at(APP_NOTIFY));
    rd_on_tick(fc_tick);
}

NATIVE_PLUGIN(force_owner_crown, "ForceOwnerCrown", FC_BUILDS, FC_NFN, FC_NDATA, fc_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&force_owner_crown)
