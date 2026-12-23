# SPDX-License-Identifier: GPL-3.0-or-later
"""RoleColorEverywhere and mentions.h: the address table on every OS, and the hooks compiled with stand-ins
for Phoenix's markup walk, run push and resolver ({data, vtable}; slot 0x50 returns an Option<u32> in two
registers). Only a plain user mention inside a walk may change."""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native
from native_c import KEEP, NATIVE, function, run

p = check_native.native_plugins()["role_color_everywhere"]
assert p["name"] == "RoleColorEverywhere" and set(p["os"]) == {"linux", "windows", "mac"}
for osname, tables in p["os"].items():
    t = tables["2.0.101989"]
    hooked = {"WALK", "RUN", "HEADING", "TEXT", "REACTOR", "VOTER", "NAME", "LINE", "PIECE", "LINE2", "PIECE2"}
    if osname == "windows":
        hooked.remove("PIECE2")  # one function for both kinds of nodes
    called = {"ROLE", "MEMBER", "READ", "DROP", "SESSION"}
    assert set(t["start"]) == {"RCE_" + x for x in hooked}, osname
    assert set(t["fn"]) == {"RCE_" + x for x in hooked | called}, osname

src = (NATIVE.parent.parent / "plugins" / "role_color_everywhere" / "native.c").read_text(encoding="utf-8")
py = (ROOT / "plugins" / "role_color_everywhere" / "plugin.py").read_text(encoding="utf-8")
assert "RESTART_NEEDED = False" in py and '#define RCE "RoleColorEverywhere"' in src

FAKES = r"""
static void *the_walk, *the_run;
static int on = 1;
static int rce_place(const char *key) { (void)key; return on; }
static uint8_t seen[MN_STYLE]; static const void *seen_ptr;
static void *fake_run(MN_PARAMS) { seen_ptr = a3; memcpy(seen, a3, MN_STYLE); return a0; }
static uint64_t link[8]; static uint8_t style[MN_STYLE];
static void *fake_walk(MN_PARAMS) {   // pushes one run, as the walk does for a mention
    ((mn_fwd_fn)the_run)(a4, "@x", (void *)2, style, link, 0, 0, 0, 0, 0, 0, 0);
    return a1;
}
struct two { uint64_t a, b; };
static uint64_t asked;
static struct two colour_of(uintptr_t data, uint64_t user) {   // Option<u32>: tag, value
    asked = user;
    struct two r = {0xdead00000000ull | (user == 7 ? 1 : 0), user == 7 ? 0xff00aa123456ull : 0x99};
    if (data != 0x5151) r.a = 0;
    return r;
}
static uintptr_t vtable[16];
static uintptr_t resolver[2];
"""
MAIN = r"""
static void check(int expect_changed, uint32_t rgb) {
    uint32_t v, c;
    memcpy(&v, seen + MN_VARIANT_AT, 4); memcpy(&c, seen + MN_COLOUR_AT, 4);
    if (expect_changed) {
        if (seen_ptr == style || v != MN_COLOURED || c != rgb) { printf("bad changed v=%u c=%x\n", v, c); exit(1); }
        for (int i = 0; i < MN_STYLE; i++)
            if ((i < MN_VARIANT_AT || i >= MN_VARIANT_AT + 4) && (i < MN_COLOUR_AT || i >= MN_COLOUR_AT + 4) && seen[i] != style[i]) { printf("byte %x\n", i); exit(1); }
    } else if (seen_ptr != style) { printf("bad: style replaced\n"); exit(1); }
}
int main(void) {
    struct native_build b;
    vtable[MN_COLOUR_SLOT / 8] = (uintptr_t)colour_of;
    resolver[0] = 0x5151; resolver[1] = (uintptr_t)vtable;
    for (int i = 0; i < MN_STYLE; i++) style[i] = (uint8_t)(0x40 + i);
    uint32_t plain = MN_PLAIN; memcpy(style + MN_VARIANT_AT, &plain, 4);
    if (rce_install_test(&b)) return 1;
    link[0] = 6; link[1] = 7;
    ((mn_fwd_fn)the_walk)(resolver, 0, 0, 0, (void *)0x77, 0, 0, 0, 0, 0, 0, 0);
    check(1, 0x123456);
    if (*mn_resolver()) { printf("resolver kept after the walk\n"); return 1; }
    link[1] = 8; ((mn_fwd_fn)the_walk)(resolver, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0); check(0, 0);     /* no colour */
    link[0] = 7; link[1] = 7; ((mn_fwd_fn)the_walk)(resolver, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0); check(0, 0);   /* @everyone */
    link[0] = 6; asked = 0;
    ((mn_fwd_fn)the_run)(0, "@x", (void *)2, style, link, 0, 0, 0, 0, 0, 0, 0); check(0, 0);   /* outside a walk */
    if (asked) { printf("asked outside a walk\n"); return 1; }
    on = 0; ((mn_fwd_fn)the_walk)(resolver, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0); check(0, 0); on = 1;   /* off */
    uint32_t role = MN_COLOURED; memcpy(style + MN_VARIANT_AT, &role, 4);
    ((mn_fwd_fn)the_walk)(resolver, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0); check(0, 0);   /* not a plain mention */
    memcpy(style + MN_VARIANT_AT, &plain, 4);
    resolver[0] = 0x1; ((mn_fwd_fn)the_walk)(resolver, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0); check(0, 0);   /* None */
    puts("ok");
    return 0;
}
"""
header = (NATIVE / "mentions.h").read_text(encoding="utf-8")
# fakes need MN_* from the header: header first, then fakes, then the plugin's callback
code = (
    r"""
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#define NATIVE_WINDOWS 0
#define LOG(...) ((void)0)
"""
    + KEEP
    + r"""
struct native_build { int x; };
static void *native_hook(const struct native_build *b, int i, void *detour);
"""
    + header
    + FAKES
    + r"""
static void *the_walk, *the_run;
static void *native_hook(const struct native_build *b, int i, void *detour) {
    (void)b; if (i == 0) { the_walk = detour; return (void *)fake_walk; } the_run = detour; return (void *)fake_run;
}
"""
    + function(src, "rce_style")
    + r"""
static int rce_install_test(const struct native_build *b) { return mn_hook_style(b, 0, 1, rce_style); }
"""
    + MAIN
)
out = run(code)
if out is None:
    print("RoleColorEverywhere: table ok; no C compiler, C half skipped")
    sys.exit(0)
assert out.strip() == "ok", out

# The names outside chat: what Phoenix's functions get, with a store that knows user 7 and role 100000000000000001
NAMES = r"""
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#define NATIVE_WINDOWS 0
#define NATIVE_LINUX 1
#define CALL_OUT(f, out, ...) (f)((out), __VA_ARGS__)
#define THREAD_VAR(type, name) static type *name(void) { static type own; return &own; }
#define MN_PARAMS void *a0, void *a1, void *a2, void *a3, void *a4, void *a5, void *a6, void *a7, \
                  void *a8, void *a9, void *a10, void *a11
#define MN_PASS a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11
typedef void *(*mn_fwd_fn)(MN_PARAMS);
static const char *off = "";
static int rce_place(const char *key) { return strcmp(key, off) != 0; }
static uint32_t mn_u32(const uint8_t *p) { uint32_t v; memcpy(&v, p, 4); return v; }
static void cr_hsla(uint32_t rgba, float out[4]) { out[0] = (float)(rgba >> 8); out[1] = out[2] = out[3] = 1; }
static uint32_t rce_colour(const void *client, uint64_t server, uint64_t user, uint64_t role) {
    if (!client || server != 5) return 0;
    return user == 7 ? 0x112233 : role == 100000000000000001ull ? 0x445566 : 0;
}
"""
NAMES += re.search(r"THREAD_VAR\(uint32_t, rce_heading_rgba\).*?(?=#if NATIVE_MAC\n// arm64: out)", src, re.S)[0]
NAMES += r"""
struct cr_table;
static struct cr_table *rce_typing;
static uint64_t fnv1a(const uint8_t *p, size_t n) { return n == 3 && !memcmp(p, "Ana", 3) ? 77 : 1; }
static const char *cr_get(struct cr_table *t, uint64_t id) { (void)t; return id == 77 ? "5 7" : NULL; }
static uint8_t a_session[64];
static uint8_t *rce_session(const uint8_t *window, void *app) { (void)window; (void)app; return a_session; }
"""
NAMES += re.search(r"typedef void \*\(\*rce_line_fn\).*?(?=#if NATIVE_MAC\n)", src, re.S)[0]
NAMES += r"""
static uint32_t got_tag, got_colour;
static void *a_name(uintptr_t v, uint32_t tag, uint32_t colour, void *arc, size_t len, void *app) {
    (void)v; (void)arc; (void)len; (void)app; got_tag = tag; got_colour = colour; return NULL;
}
static int names = 1;
static void *a_row(void *out, const uint64_t *state, size_t index) {
    (void)state; (void)index;
    if (names) rce_name(0x13, 0, 0, NULL, 0, NULL);
    return out;
}
static uint32_t text_was;
static void *a_text(void *node, uint32_t rgba) { text_was = rgba; return node; }
static void *a_heading(MN_PARAMS) { rce_text(a0, 0xaaaaaaff); uint32_t first = text_was; rce_text(a0, 0xbbbbbbff); return text_was == 0xbbbbbbff ? (void *)(uintptr_t)first : NULL; }
static uint32_t heading(const char *id, uint64_t server) {
    void *x = NULL;
    return (uint32_t)(uintptr_t)rce_heading((void *)id, (void *)strlen(id), x, x, (void *)1, (void *)server, x, x, x, x, a_session, x);
}
static uint8_t piece_style[RCE_PIECE_STYLE];
static void *a_piece(void *out, void *text, const void *style) { (void)text; memcpy(piece_style, style, sizeof piece_style); return out; }
static void *a_line(void *pieces, size_t count, void *theme, uintptr_t d) { (void)count; (void)d; return rce_piece0(NULL, pieces, theme); }
static uint32_t piece(const char *name, uint32_t bold) {
    uintptr_t text[3] = {0, (uintptr_t)name, strlen(name)};
    uint32_t style[RCE_PIECE_STYLE / 4] = {bold}, tag;
    float hue;
    rce_line0(text, 1, style, 0);
    memcpy(&tag, piece_style + 8, 4); memcpy(&hue, piece_style + 12, 4);
    return tag ? (uint32_t)hue : 0;
}
#define CHECK(x) do { if (!(x)) { printf("bad: %s\n", #x); return 1; } } while (0)
int main(void) {
    uint64_t people[2][5] = {{0, 0, 7}, {0, 0, 8}};
    uint64_t list[5] = {0, 0, 0, (uintptr_t)people, 2};
    uint64_t rows_data[3][2] = {{0, 0}, {2, 0}, {2, 1}};
    uint64_t rows[5] = {0, 0, 0, (uintptr_t)rows_data, 3};
    uint64_t state[5] = {1, 5, (uintptr_t)list, 1, 1}, votes[5] = {1, 5, (uintptr_t)rows, (uintptr_t)list, 1};
    rce_orig_reactor = rce_orig_voter = a_row;
    rce_orig_name = a_name;
    rce_reactor(NULL, state, 0); CHECK(got_tag == 10 && got_colour == 0x112233ff);
    rce_name(0, 0, 0, NULL, 0, NULL); CHECK(got_tag == 0);              // only the next name
    rce_reactor(NULL, state, 1); CHECK(got_tag == 0);                   // no colour
    rce_reactor(NULL, state, 2); CHECK(got_tag == 0);                   // past the end
    state[0] = 0; rce_reactor(NULL, state, 0); CHECK(got_tag == 0);     // not in a server
    state[0] = 1; off = "reactions"; rce_reactor(NULL, state, 0); CHECK(got_tag == 0);
    names = 0; off = ""; rce_reactor(NULL, state, 0);
    rce_name(0, 0, 0, NULL, 0, NULL); CHECK(got_tag == 0); names = 1;   // a row without a name leaves nothing
    rce_voter(NULL, votes, 1); CHECK(got_tag == 10 && got_colour == 0x112233ff);
    rce_voter(NULL, votes, 0); CHECK(got_tag == 0);                     // not a person
    rce_voter(NULL, votes, 3); CHECK(got_tag == 0);
    rce_orig_text = a_text; rce_orig_heading = a_heading;
    CHECK(heading("100000000000000001", 5) == 0x445566ff);
    CHECK(heading("100000000000000002", 5) == 0xaaaaaaff && heading("online", 5) == 0xaaaaaaff);
    CHECK(heading("10000000000000000x", 5) == 0xaaaaaaff && heading("100000000000000001", 6) == 0xaaaaaaff);
    off = "list"; CHECK(heading("100000000000000001", 5) == 0xaaaaaaff); off = "";
    rce_orig_line[0] = a_line; rce_orig_piece[0] = a_piece;
    CHECK(piece("Ana", 1) == 0x112233 && !piece("Ana", 0) && !piece("Ben", 1));
    off = "typing"; CHECK(!piece("Ana", 1));
    puts("ok");
    return 0;
}
"""
out = run(NAMES)
assert out.strip() == "ok", out
print("RoleColorEverywhere native ok")


def test_role_color_everywhere_files():
    from parity_common import P, dispatch, turn_on

    N = "RoleColorEverywhere"
    rce = P[N]
    turn_on(N)
    rce.typing.clear()
    dispatch("VOICE_STATE_UPDATE", {"guild_id": "5", "channel_id": "50", "user_id": "31", "session_id": "x"})
    assert rce.FILE.lines["31"] == "5"
    dispatch("VOICE_STATE_UPDATE", {"guild_id": None, "channel_id": "60", "user_id": "32", "session_id": "x"})
    assert "32" not in rce.FILE.lines  # a call in a DM: no roles

    def types(uid, name, gid="5", nick=None):
        member = {"nick": nick, "user": {"id": uid, "username": name.lower(), "global_name": name}}
        dispatch(
            "TYPING_START", {"channel_id": "9", "guild_id": gid, "user_id": uid, "member": member if gid else None}
        )
        return rce.TYPING.lines.get(str(rce.name_key(nick or name)))

    assert rce.name_key("") == 0xCBF29CE484222325  # as fnv1a in the native half
    assert types("31", "Ana") == "5 31" and types("31", "Ana", nick="Annie") == "5 31"
    assert types("33", "Ana") == "0", "two with one name: no colour"
    assert types("34", "Zoe", gid=None) is None


test_role_color_everywhere_files()
