// SPDX-License-Identifier: GPL-3.0-or-later
// RoleColorEverywhere: names in the colour of their role, in mentions (mentions.h), voice channels,
// the lists of who reacted and who voted, and a role's own colour on its heading in the member list.

// Phoenix has every colour in its store. A mention's comes from the walk's own resolver, the others
// are looked up here, with the store locked for reading as Phoenix's own code does.

#include "../../preload/native/mentions.h"
#include "native.addr.h"

#define RCE "RoleColorEverywhere"

static const struct native_build *rce_b;
static struct cr_table *rce_file;     // "user id<TAB>server", for people in voice
static struct cr_table *rce_typing;   // "fnv1a of a name<TAB>server user", for people typing

static int rce_place(const char *key) { return native_on(RCE) && native_setting_on(RCE, key, 1); }

// The store

typedef void *(*rce_read_fn)(void *out, const void *client, const void *location);
typedef void (*rce_drop_fn)(void *guard);
typedef void *(*rce_role_fn)(void *out, uintptr_t store, uint64_t tag, uint64_t server, uint64_t role);

// member colour(store, server, user), an Option<u32> in two registers, as mn_pair in mentions.h
#if NATIVE_WINDOWS
__asm__(
    ".text\n"
    ".intel_syntax noprefix\n"
    ".p2align 4\n"
    "oncord_rce_pair:\n"                // (method rcx, a rdx, b r8, c r9) -> tag | colour << 32
    "    sub rsp, 40\n"
    "    mov rax, rcx\n"
    "    mov rcx, rdx\n"
    "    mov rdx, r8\n"
    "    mov r8, r9\n"
    "    call rax\n"
    "    add rsp, 40\n"
    "    shl rdx, 32\n"
    "    mov eax, eax\n"
    "    or rax, rdx\n"
    "    ret\n"
    ".att_syntax prefix\n");
uint64_t oncord_rce_pair(uintptr_t method, uintptr_t a, uint64_t b, uint64_t c);
static uint64_t rce_pair(uintptr_t store, uint64_t server, uint64_t user) {
    return oncord_rce_pair((uintptr_t)NATIVE_AT(rce_b, RCE_MEMBER), store, server, user);
}
#else
static uint64_t rce_pair(uintptr_t store, uint64_t server, uint64_t user) {
    typedef struct mn_two (*member_fn)(uintptr_t, uint64_t, uint64_t);
    struct mn_two r = ((member_fn)NATIVE_AT(rce_b, RCE_MEMBER))(store, server, user);
    return (uint32_t)r.a | (uint64_t)(uint32_t)r.b << 32;
}
#endif

// A member's or (user 0) a role's colour in a server, 0xRRGGBB, or 0
static uint32_t rce_colour(const void *client, uint64_t server, uint64_t user, uint64_t role) {
    if (!client || !*(const uintptr_t *)client || !server) return 0;
    _Alignas(16) uint64_t guard[8] = {0};
    CALL_OUT((rce_read_fn)NATIVE_AT(rce_b, RCE_READ), guard, client, (const void *)(base + B->div_location));
    if (!guard[0]) return 0;
    uintptr_t store = guard[0] + 0x10;
    uint32_t rgb = 0;
    if (user) {
        uint64_t got = rce_pair(store, server, user);
        if ((uint32_t)got == 1) rgb = (uint32_t)(got >> 32) & 0xffffff;
    } else if (role) {
        _Alignas(16) uint64_t found[4] = {0};   // the name (an Arc), its length, the colour
        CALL_OUT((rce_role_fn)NATIVE_AT(rce_b, RCE_ROLE), found, store, 1, server, role);
        if (found[0]) {
            rgb = (uint32_t)found[2] & 0xffffff;
            // the store has the name too and is locked, so this is never the last one
            __atomic_sub_fetch((uint64_t *)found[0], 1, __ATOMIC_RELEASE);
        }
    }
    ((rce_drop_fn)NATIVE_AT(rce_b, RCE_DROP))(guard);
    return rgb;
}

// Mentions

static int rce_style(uint64_t user, uint8_t *style) {
    if (!rce_place("mentions")) return 0;
    if (mn_u32(style + MN_VARIANT_AT) != MN_PLAIN) return 0;   // not asked when it can't be used
    return mn_recolour(style, mn_member_colour(user));
}

// Voice channels: the names Phoenix draws with a DisplayName called "voice-user-name" and so on

typedef uint8_t *(*rce_session_fn)(uint32_t low, uint32_t high, void *app);

// The session, or NULL. It belongs to a view: one of those being drawn, else the last that had it.
// (Phoenix looks a view up by its id, so one that is gone has none.)
#define RCE_VIEWS_AT 0x2e30   // in the window: the views being drawn, a Vec (capacity, pointer, length)
static struct {
    void *app;
    uint32_t low, high;
} rce_view;
static uint8_t *rce_session(const uint8_t *window, void *app) {
    rce_session_fn of = (rce_session_fn)NATIVE_AT(rce_b, RCE_SESSION);
    uint8_t *session = rce_view.app ? of(rce_view.low, rce_view.high, rce_view.app) : NULL;
    uint64_t v[3], view;
    if (session || !window || !mem_read(v, window + RCE_VIEWS_AT, sizeof v) || v[2] > v[0] || v[0] > 4096) return session;
    while (v[2] && !session && mem_read(&view, (const void *)(uintptr_t)(v[1] + 8 * --v[2]), sizeof view)) {
        session = of((uint32_t)view, (uint32_t)(view >> 32), app);
        if (session) rce_view.app = app, rce_view.low = (uint32_t)view, rce_view.high = (uint32_t)(view >> 32);
    }
    return session;
}

static int rce_voice_on(void) { return rce_place("voice"); }

static int rce_voice_name(const uint8_t *self, const uint8_t *window, void *app, float hsla[4]) {
    if (native_on(RCE)) rce_session(window, app);   // any name: the typing line has no view to ask with
    if (self[NAME_ID_KIND] != 5) return 0;
    const uint8_t *s = self + NAME_ID_TEXT;
    const char *text;
    size_t n;
    if (*s < 0x18) text = (const char *)s + 1, n = *s;
    else if (*s == 0x18) text = *(const char *const *)(s + 8), n = *(const size_t *)(s + 0x10);
    else return 0;
    if (n < 15 || memcmp(text, "voice-user-name", 15) || !rce_voice_on()) return 0;
    uint64_t user = *(const uint64_t *)(self + NAME_ID);
    const char *server = cr_get(rce_file, user);
    if (!server) return 0;
    uint8_t *session = rce_session(window, app);
    uint32_t rgb = session ? rce_colour(session + 0x20, strtoull(server, NULL, 10), user, 0) : 0;
    if (rgb) cr_hsla(rgb << 8 | 0xff, hsla);
    return rgb != 0;
}

// Role headings

THREAD_VAR(uint32_t, rce_heading_rgba)   // for the text of the heading being made
static mn_fwd_fn rce_orig_heading;
typedef void *(*rce_text_fn)(void *node, uint32_t rgba);
static rce_text_fn rce_orig_text;

static void *rce_text(void *node, uint32_t rgba) {
    uint32_t ours = *rce_heading_rgba();
    *rce_heading_rgba() = 0;
    return rce_orig_text(node, ours ? ours : rgba);
}

static void *rce_heading(MN_PARAMS) {
    const char *id = (const char *)a0;
    size_t len = (size_t)a1;
    uint64_t role = 0;
    if (id && len >= 15 && len <= 20)   // a role's id, not "online" or "offline"
        for (size_t i = 0; i < len; i++) {
            if (id[i] < '0' || id[i] > '9') {
                role = 0;
                break;
            }
            role = role * 10 + (uint64_t)(id[i] - '0');
        }
    uint32_t rgb = 0;
    if (role && (uint64_t)a4 == 1 && a10 && rce_place("list")) rgb = rce_colour((uint8_t *)a10 + 0x20, (uint64_t)a5, 0, role);
    *rce_heading_rgba() = rgb ? rgb << 8 | 0xff : 0;
    void *r = rce_orig_heading(MN_PASS);
    *rce_heading_rgba() = 0;
    return r;
}

// Who reacted, who voted: the row says whose name it draws, and the next name text takes the colour

THREAD_VAR(uint32_t, rce_name_rgba)
typedef void *(*rce_row_fn)(void *out, const uint64_t *state, size_t index);
typedef void *(*rce_name_fn)(uintptr_t variant, uint32_t tag, uint32_t colour, void *arc, size_t len, void *app);
static rce_row_fn rce_orig_reactor;
static rce_name_fn rce_orig_name;

static void *rce_name(uintptr_t variant, uint32_t tag, uint32_t colour, void *arc, size_t len, void *app) {
    uint32_t ours = *rce_name_rgba();
    *rce_name_rgba() = 0;
    if (ours) tag = 10, colour = ours;
    return rce_orig_name(variant, tag, colour, arc, len, app);
}

static void rce_next_name(const char *place, uint64_t tag, uint64_t server, uint64_t user, const void *client) {
    uint32_t rgb = tag == 1 && rce_place(place) ? rce_colour(client, server, user, 0) : 0;
    *rce_name_rgba() = rgb ? rgb << 8 | 0xff : 0;
}

// The user of person `index` in a list of them
static uint64_t rce_person(const uint8_t *people, size_t index) {
    if (!people || index >= *(const size_t *)(people + 0x20)) return 0;
    return *(const uint64_t *)(*(const uint8_t *const *)(people + 0x18) + index * 0x28 + 0x10);
}

static __attribute__((used)) void *rce_reactor(void *out, const uint64_t *state, size_t index) {
    uint64_t user = rce_person((const uint8_t *)state[2], index);
    rce_next_name("reactions", state[0], state[1], user, state + 3);
    void *r = CALL_OUT(rce_orig_reactor, out, state, index);
    *rce_name_rgba() = 0;
    return r;
}

#if NATIVE_LINUX
static rce_row_fn rce_orig_voter;
static void *rce_voter(void *out, const uint64_t *state, size_t index) {
    const uint8_t *rows = (const uint8_t *)state[2];
    uint64_t user = 0;
    if (rows && index < *(const size_t *)(rows + 0x20)) {
        const uint64_t *row = *(const uint64_t *const *)(rows + 0x18) + index * 2;
        if (row[0] == 2) user = rce_person((const uint8_t *)state[3], row[1]);
    }
    rce_next_name("polls", state[0], state[1], user, state + 4);
    void *r = CALL_OUT(rce_orig_voter, out, state, index);
    *rce_name_rgba() = 0;
    return r;
}
#else
typedef void *(*rce_voter_fn)(const uint64_t *person, uint64_t tag, uint64_t server, const void *client, void *app);
static rce_voter_fn rce_orig_voter;
static void *rce_voter(const uint64_t *person, uint64_t tag, uint64_t server, const void *client, void *app) {
    rce_next_name("polls", tag, server, person[2], client);
    void *r = rce_orig_voter(person, tag, server, client, app);
    *rce_name_rgba() = 0;
    return r;
}
#endif

#if NATIVE_MAC
// arm64: out comes in x8; the stub moves it to the first argument.
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_rce_reactor_stub\n"
    "_oncord_rce_reactor_stub:\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _rce_reactor\n");
void oncord_rce_reactor_stub(void);
#define RCE_REACTOR_DETOUR ((void *)oncord_rce_reactor_stub)
#else
#define RCE_REACTOR_DETOUR ((void *)rce_reactor)
#endif

// The typing line: its bold pieces are names, and Python says whose

typedef void *(*rce_line_fn)(void *pieces, size_t count, void *theme, uintptr_t d);
typedef void *(*rce_piece_fn)(void *out, void *text, const void *style);
THREAD_VAR(int, rce_in_line)
static rce_line_fn rce_orig_line[2];
static rce_piece_fn rce_orig_piece[2];
#define RCE_PIECE_STYLE 0x6c

static void *rce_line(int k, void *pieces, size_t count, void *theme, uintptr_t d) {
    *rce_in_line() = rce_place("typing");
    void *r = rce_orig_line[k](pieces, count, theme, d);
    *rce_in_line() = 0;
    return r;
}
static void *rce_line0(void *pieces, size_t count, void *theme, uintptr_t d) { return rce_line(0, pieces, count, theme, d); }
static void *rce_line1(void *pieces, size_t count, void *theme, uintptr_t d) { return rce_line(1, pieces, count, theme, d); }

static void *rce_piece(int k, void *out, void *text, const void *style) {
    _Alignas(16) uint8_t ours[RCE_PIECE_STYLE];
    if (*rce_in_line() && mn_u32(style) == 1) {
        const uintptr_t *name = text;   // a String: capacity, address, length
        const char *who = cr_get(rce_typing, fnv1a((const uint8_t *)name[1], name[2]));
        uint8_t *session = who ? rce_session(NULL, NULL) : NULL;
        char *user = NULL;
        uint64_t server = who ? strtoull(who, &user, 10) : 0;
        uint32_t rgb = session && server ? rce_colour(session + 0x20, server, strtoull(user, NULL, 10), 0) : 0;
        if (rgb) {
            uint32_t some = 1;
            float hsla[4];
            memcpy(ours, style, sizeof ours);
            cr_hsla(rgb << 8 | 0xff, hsla);
            memcpy(ours + 8, &some, 4);
            memcpy(ours + 12, hsla, sizeof hsla);
            style = ours;
        }
    }
    return CALL_OUT(rce_orig_piece[k], out, text, style);
}
static __attribute__((used)) void *rce_piece0(void *out, void *text, const void *style) { return rce_piece(0, out, text, style); }
static __attribute__((used)) void *rce_piece1(void *out, void *text, const void *style) { return rce_piece(1, out, text, style); }

#if NATIVE_MAC
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_rce_piece0_stub\n"
    "_oncord_rce_piece0_stub:\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _rce_piece0\n"
    ".p2align 2\n"
    ".private_extern _oncord_rce_piece1_stub\n"
    "_oncord_rce_piece1_stub:\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _rce_piece1\n");
void oncord_rce_piece0_stub(void);
void oncord_rce_piece1_stub(void);
#define RCE_PIECE0 ((void *)oncord_rce_piece0_stub)
#define RCE_PIECE1 ((void *)oncord_rce_piece1_stub)
#else
#define RCE_PIECE0 ((void *)rce_piece0)
#define RCE_PIECE1 ((void *)rce_piece1)
#endif

static void rce_install(const struct native_build *b) {
    rce_b = b;
    if (mn_hook_style(b, RCE_WALK, RCE_RUN, rce_style)) fprintf(stderr, "[oncord] " RCE ": couldn't hook, off\n");
    else LOG(RCE ": colours user mentions\n");
    rce_file = cr_table("native-role-colors.txt");
    name_colour = rce_voice_name;
    name_colour_on = rce_voice_on;
    // what takes a colour first: nothing sets one until its own hook is in
    rce_orig_text = (rce_text_fn)native_hook(b, RCE_TEXT, (void *)rce_text);
    if (rce_orig_text) rce_orig_heading = (mn_fwd_fn)native_hook(b, RCE_HEADING, (void *)rce_heading);
    rce_orig_name = (rce_name_fn)native_hook(b, RCE_NAME, (void *)rce_name);
    if (rce_orig_name) {
        rce_orig_reactor = (rce_row_fn)native_hook(b, RCE_REACTOR, RCE_REACTOR_DETOUR);
        rce_orig_voter = (__typeof__(rce_orig_voter))native_hook(b, RCE_VOTER, (void *)rce_voter);
    }
    rce_typing = cr_table("native-role-colors-typing.txt");
    rce_orig_piece[0] = (rce_piece_fn)native_hook(b, RCE_PIECE, RCE_PIECE0);
    if (rce_orig_piece[0]) rce_orig_line[0] = (rce_line_fn)native_hook(b, RCE_LINE, (void *)rce_line0);
    if (b->fn[RCE_PIECE2].addr) rce_orig_piece[1] = (rce_piece_fn)native_hook(b, RCE_PIECE2, RCE_PIECE1);
    if (rce_orig_piece[b->fn[RCE_PIECE2].addr != 0]) rce_orig_line[1] = (rce_line_fn)native_hook(b, RCE_LINE2, (void *)rce_line1);
    LOG(RCE ": role headings %s, reactions %s, votes %s, typing %s\n", rce_orig_heading ? "in" : "off", rce_orig_reactor ? "in" : "off",
        rce_orig_voter ? "in" : "off", rce_orig_line[0] && rce_orig_line[1] ? "in" : "off");
}

NATIVE_PLUGIN(role_color_everywhere, "RoleColorEverywhere", RCE_BUILDS, RCE_NFN, RCE_NDATA, rce_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&role_color_everywhere)
