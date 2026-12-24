# SPDX-License-Identifier: GPL-3.0-or-later
"""PlatformIndicators' three switches (list, badges, messages) on the native side: name_render_hook reads
the DisplayName's element id and checks that place's switch before drawing icons."""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from native_c import KNOWN, defines, function, run

src = (ROOT / "plugins" / "platform_indicators" / "native.c").read_text(encoding="utf-8")
hook = function(src, "name_render_hook")
# the place is read before the original runs (render takes self), checked right after
assert hook.index("name_place(self)") < hook.index("orig_name_render") < hook.index("place_on(place)"), hook
for key in ("list", "badges", "messages"):
    assert f'"{key}"' in function(src, "place_on")

code = (
    r"""
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
static int log_on, logged;
#define LOG(...) (logged++)
static int table_no = 1;            /* a new number: the state file was read again */
static const char *set_list, *set_badges, *set_messages;
static int setting_reads;
static unsigned state_gen(void) { return (unsigned)table_no; }
static const char *native_setting(const char *plugin, const char *key, const char *type) {
    setting_reads++;
    if (strcmp(plugin, "PlatformIndicators") || strcmp(type, "bool")) return NULL;
    return !strcmp(key, "list") ? set_list : !strcmp(key, "badges") ? set_badges : !strcmp(key, "messages") ? set_messages : NULL;
}
"""
    + "\n".join(ln for ln in src.splitlines() if ln.startswith("#define NAME_ID_"))
    + "\n"
    + re.search(r"^enum \{\s*PLACE_LIST.*?;", src, re.M | re.S).group(0)
    + "\n"
    + function(src, "name_place")
    + function(src, "place_on")
    + r"""
static uint8_t self[0x200];
/* a DisplayName whose element id is (name, number): name in one of Phoenix's three string forms */
static const uint8_t *named(const char *name, int form) {
    static char shared[64];
    memset(self, 0, sizeof self);
    size_t n = strlen(name);
    self[NAME_ID_KIND] = 5;
    uint8_t *s = self + NAME_ID_TEXT;
    if (form == 0) { s[0] = (uint8_t)n; memcpy(s + 1, name, n); }                       /* inline */
    else if (form == 1) { const char *p = name; s[0] = 0x18; memcpy(s + 8, &p, 8); memcpy(s + 0x10, &n, 8); }
    else { char *p = shared; memcpy(shared + 16, name, n); s[0] = 0x19; memcpy(s + 8, &p, 8); memcpy(s + 0x10, &n, 8); }
    return self;
}
static void place_is(const char *name, int want) {
    for (int form = 0; form < 3; form++) {
        if (form == 0 && strlen(name) > 23) continue;
        int got = name_place(named(name, form));
        if (got != want) { printf("%s (form %d): place %d, want %d\n", name, form, got, want); exit(1); }
    }
}
int main(void) {
    place_is("message-styled-name", PLACE_MESSAGES);
    place_is("reply-styled-name", PLACE_MESSAGES);
    place_is("thread-styled-name", PLACE_MESSAGES);
    place_is("profile-name", PLACE_BADGES);
    place_is("name", PLACE_LIST);
    place_is("dm-name", PLACE_LIST);
    place_is("friend-name", PLACE_LIST);
    place_is("dm-header-styled-name", PLACE_LIST);
    place_is("now-playing-member-name", PLACE_LIST);
    place_is("profile-names", PLACE_LIST);          /* same length as none of them, or a near miss */
    place_is("message-styled-nam3", PLACE_LIST);
    named("message-styled-name", 1);
    self[NAME_ID_KIND] = 2;                           /* not a (name, number) id: as before, the list */
    if (name_place(self) != PLACE_LIST) { puts("id kind"); return 1; }
    named("profile-name", 1);
    self[NAME_ID_TEXT] = 0x1a;                        /* a string kind we don't know */
    if (name_place(self) != PLACE_LIST) { puts("string kind"); return 1; }

    /* the switches: missing = on (Vencord's defaults) */
    for (int k = 0; k < NPLACES; k++) if (!place_on(k)) { printf("switch %d off with no settings\n", k); return 1; }
    int reads = setting_reads;
    for (int i = 0; i < 100; i++) place_on(PLACE_LIST);
    if (setting_reads != reads) { puts("read the settings again for the same table"); return 1; }
    set_list = "1"; set_badges = "0"; set_messages = "1"; table_no++;
    if (!place_on(PLACE_LIST) || place_on(PLACE_BADGES) || !place_on(PLACE_MESSAGES)) { puts("badges off"); return 1; }
    set_list = "0"; set_badges = "1"; set_messages = "1"; table_no++;
    if (place_on(PLACE_LIST) || !place_on(PLACE_BADGES) || !place_on(PLACE_MESSAGES)) { puts("list off"); return 1; }
    set_list = "1"; set_badges = "1"; set_messages = "0"; table_no++;
    if (!place_on(PLACE_LIST) || !place_on(PLACE_BADGES) || place_on(PLACE_MESSAGES)) { puts("messages off"); return 1; }

    /* the debug log: each name once */
    log_on = 1; logged = 0;
    for (int i = 0; i < 5; i++) name_place(named("profile-name", 1));
    if (logged != 1) { printf("logged %d times\n", logged); return 1; }
    puts("ok");
    return 0;
}
"""
)
out = run(code)
if out is None:
    print("PlatformIndicators places: no C compiler, skipped")
    sys.exit(0)
assert out.strip() == "ok", out

# the gap goes right after the name, and only when there are icons: a name with none stays as Phoenix drew it
assert (
    hook.index("if (!icons || ")
    < hook.index("DIV_NEW")
    < hook.index("box + 0x40, out")
    < hook.index("push_name_gap(box)")
    < hook.index("for (int k = 0; k < NDEVICES; k++) {")
), hook
gap = (
    r"""
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#define CALL_OUT(f, out, ...) (f)((out), __VA_ARGS__)
typedef uint8_t buf[0x300] __attribute__((aligned(16)));
typedef void *(*div_new_fn)(void *out, const void *location);
typedef void *(*into_any_fn)(void *out, void *div);
typedef void (*push_fn)(void *children, void *element);
enum { DIV_NEW, DIV_INTO_ANY, CHILDREN_PUSH };
static uintptr_t base;
static struct { uintptr_t div_location; } b_, *B = &b_;
static uint8_t style[0x280], inter[0x450], made[0x300];
static int pushed;
static void *div_new(void *out, const void *loc) { (void)loc; memset(out, 0, 0x88); *(void **)((uint8_t *)out + 8) = inter; return out; }
static void *into_any(void *out, void *div) { memcpy(made, div, 0x88); memcpy(out, "ANY", 4); return out; }
static void push(void *children, void *any) { pushed += !strcmp(any, "ANY") && children == (void *)0x1040; }
static void *at(int f) { return f == DIV_NEW ? (void *)div_new : f == DIV_INTO_ANY ? (void *)into_any : (void *)push; }
"""
    + defines(src, "NAME_GAP_PX")
    + "\n"
    + function(src, "push_name_gap")
    + r"""
int main(void) {
    *(uint8_t **)(inter + 0x448) = style;
    memset(style, 0xee, sizeof style);
    push_name_gap((uint8_t *)0x1000);
    uint32_t tag; float px;
    memcpy(&tag, style + 0x1e8, 4); memcpy(&px, style + 0x1ec, 4);
    printf("%u %g %d %d\n", tag, px, style[0x1f0] == 0xee, pushed);
    return 0;
}
"""
)
out = run(gap)
assert out is None or out.split() == ["0", "4", "1", "1"], out

# Friends rows: the name check is patched while the plugin and its "list" switch are on and restored when off,
# and only over the expected bytes.
patch = function(src, "friend_rows_sync")
assert "friend_rows_sync(platforms_on() && place_on(PLACE_LIST));" in function(src, "name_render_hook")
for want in (
    "0xcdefd6c, 4, {0x84, 0xc0, 0x74, 0x5d}, {0x84, 0xc0, 0x66, 0x90}",
    "0x2a7c26e, 8, {0x84, 0xc0, 0x0f, 0x84, 0x99, 0x00, 0x00, 0x00}, {0x84, 0xc0, 0x66, 0x0f, 0x1f, 0x44, 0x00, 0x00}",
    "0x101e9952c, 8, {0x4a, 0x41, 0x20, 0x91, 0x80, 0x02, 0x00, 0x34}, {0x4a, 0x41, 0x20, 0x91, 0x1f, 0x20, 0x03, 0xd5}",
):
    assert want in src, want
code = (
    r"""
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#define LOG(...) ((void)0)
struct friend_patch { const char *version; uintptr_t addr; uint8_t n; uint8_t from[8], to[8]; };
static const struct friend_patch FRIEND_PATCHES[] = {
    {"1.0.0", 0x20, 4, {1}, {2}}, {"2.0.101989", 0x10, 4, {0x84, 0xc0, 0x74, 0x5d}, {0x84, 0xc0, 0x66, 0x90}}, {0}};
static uint8_t image[0x40];
static uintptr_t base, code_start = 0, code_end = sizeof image;
static struct { const char *version; } build = {"2.0.101989"}, *B = &build;
"""
    + KNOWN
    + r"""
static int writes;
static int friend_write(uint8_t *at_, const uint8_t *bytes, size_t n) { writes++; memcpy(at_, bytes, n); return 0; }
static int friend_patched;
"""
    + patch
    + r"""
static void show(void) { printf("%02x%02x%02x%02x/%d/%d ", image[0x10], image[0x11], image[0x12], image[0x13], friend_patched, writes); }
int main(void) {
    base = (uintptr_t)image;
    memcpy(image + 0x10, FRIEND_PATCHES[1].from, 4);
    build.version = "2.0.999999";            /* another build: never touched */
    friend_rows_sync(1); show();
    build.version = "2.0.101989"; friend_patched = 0;
    friend_rows_sync(0); show();             /* off from the start: nothing written */
    friend_rows_sync(1); show();             /* on: patched */
    friend_rows_sync(1); show();             /* again: nothing more */
    friend_rows_sync(0); show();             /* off: Phoenix's bytes back */
    image[0x13] = 0x5e;                      /* not what we expect: left alone, for good */
    friend_rows_sync(1); show();
    friend_rows_sync(0); friend_rows_sync(1); show();
    printf("\n");
    return 0;
}
"""
)
out = run(code)
assert out is None or out.split() == [
    "84c0745d/-1/0",
    "84c0745d/0/0",
    "84c06690/1/1",
    "84c06690/1/1",
    "84c0745d/0/2",
    "84c0745e/-1/2",
    "84c0745e/-1/2",
], out

# Chat names (native.chat.c): the header's rows are UserMessagesPronouns' on every OS; pic_label adds one icon
# node per device of the message's author, the first after a gap, only with "messages" on.
chat = (ROOT / "plugins" / "platform_indicators" / "native.chat.c").read_text(encoding="utf-8")
ump = (ROOT / "plugins" / "user_messages_pronouns" / "native.addr.h").read_text(encoding="utf-8")


def rows(text, pre):
    return [
        re.sub(r"\s+", "", ln.split("//")[0].split("]", 1)[1])
        for ln in text.splitlines()
        if f"[{pre}_" in ln and "=" in ln
    ]


assert rows(chat, "PIC") == rows(ump, "UMP") and len(rows(chat, "PIC")) == 11 * chat.count('{"2.'), (
    rows(chat, "PIC"),
    rows(ump, "UMP"),
)
assert '#include "../plugins/platform_indicators/native.chat.c"' in (ROOT / "preload" / "oncord_native.c").read_text(
    encoding="utf-8"
)
assert "pic_install();" in function(src, "install_platforms")
cr = (ROOT / "preload" / "native" / "chat_rows.h").read_text(encoding="utf-8")
label = (
    r"""
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#define NATIVE_MAC 0
enum { DESKTOP, MOBILE, WEB, EMBEDDED, NDEVICES };
enum { PLACE_LIST, PLACE_BADGES, PLACE_MESSAGES };
enum { NODE_NEW, SVG_NEW_STR, SVG_CHILD };
struct devices { uint64_t id; uint32_t rgba[NDEVICES]; };
typedef void *(*svg_new_fn)(void *out, const char *path, size_t len, float size);
typedef void *(*svg_child_fn)(void *node, void *svg);
typedef void *(*node0_fn)(void);
struct cr_table;
static int on = 1, messages = 1;
static int platforms_on(void) { return on; }
static int place_on(int p) { return p == PLACE_MESSAGES ? messages : 1; }
static const char *cr_get(struct cr_table *t, uint64_t m) { (void)t; return m == 1 ? "77" : m == 2 ? "" : m == 3 ? "88" : NULL; }
static struct devices bob = {77, {0x23a55aff, 0, 0xf0b232ff, 0}};
static struct devices devices_for(uint64_t id) { return id == 77 ? bob : (struct devices){0}; }
static struct cr_table *pic_authors;
/* a node: its text, its style (a StyleRefinement's bytes), its children in order */
struct node { char text[64]; uint8_t style[0x280]; struct node *kids[8]; int n; };
static struct node pool[32]; static int npool;
static struct node *mk(const char *t) { struct node *n = &pool[npool++]; memset(n, 0, sizeof *n); memset(n->style, 0xee, sizeof n->style); snprintf(n->text, 64, "%s", t); return n; }
static char last_svg[64];
static void *node_new(void) { return mk(""); }
static void *svg_new(void *o, const char *path, size_t len, float size) { snprintf(last_svg, 64, "%.*s@%g", (int)len, path, size); return o; }
static void *svg_child(void *node, void *svg) {
    uint32_t has, rgba; memcpy(&has, (char *)svg + 8, 4); memcpy(&rgba, (char *)svg + 12, 4);
    snprintf(((struct node *)node)->text, 64, "%s:%s:%08x", last_svg + 6, has ? "c" : "-", rgba); return node; }
static void *at(int f) { return f == NODE_NEW ? (void *)node_new : f == SVG_NEW_STR ? (void *)svg_new : (void *)svg_child; }
static void *(*cr_node_add)(void *, void *);
static void *add(void *p, void *c) { struct node *n = p; n->kids[n->n++] = c; return p; }
static uint8_t *style(void **n) { return ((struct node *)*n)->style; }
static void *cr_add(void *node, void *child) { return node && child && cr_node_add ? cr_node_add(node, child) : node; }
typedef uint8_t *(*cr_style_fn)(void **node);
static cr_style_fn cr_node_style = style;
static void *(*cr_node_new)(void) = node_new;
static char cr_line_token;
static void *row;
static void **cr_row(void) { return &row; }
static void *cr_text_node(const char *t, uint32_t rgba) { (void)rgba; return mk(t); }
"""
    + "\n".join(ln for ln in cr.splitlines() if ln.startswith(("#define CR_S_", "#define CR_LABEL_GAP")))
    + "\n"
    + "\n".join(function(cr, f) for f in ("cr_put", "cr_after_name"))
    + "\n"
    + defines(cr, "CR_ICON_PX", "CR_SVG_COLOUR")
    + "\n"
    + function(cr, "cr_icon")
    + "\n"
    + function(chat, "pic_label")
    + r"""
static void *text_label(void *line, const char *t) { return cr_after_name(line, mk(t)); }   /* as cr_label does */
static void show(uint64_t m, int others) {
    npool = 0; cr_node_add = add; *cr_row() = NULL;
    void *token = &cr_line_token;                           /* what cr_line_extras hands the callbacks */
    struct node *r = pic_label(token, m);                   /* icons (cr_hook_icons): first */
    if (others) r = text_label(text_label(r, "she/her"), "120ms");
    if ((void *)r == token) { printf("[]\n"); return; }
    float gap; uint32_t tag, stag; memcpy(&tag, r->style + CR_S_GAP, 4); memcpy(&gap, r->style + CR_S_GAP + 4, 4);
    printf("[");
    for (int i = 0; i < r->n; i++) {
        struct node *k = r->kids[i];
        float shrink, mr; uint32_t mtag;
        memcpy(&stag, k->style + CR_S_SHRINK, 4); memcpy(&shrink, k->style + CR_S_SHRINK + 4, 4);
        memcpy(&mtag, k->style + CR_S_MARGIN_RIGHT, 4); memcpy(&mr, k->style + CR_S_MARGIN_RIGHT + 4, 4);
        printf("%s%s%s", i ? " " : "", strcmp(k->text, "\xe2\x80\x8b") ? k->text : "ZWSP",
               stag == 1 && shrink == 0 ? "" : "(shrinks)");
        if (mtag == 0 && mr != 0) printf("<%g", mr);
        if (k->style[CR_S_ALIGN_SELF] == 4) printf("|centre");
    }
    printf("] row %d/%d/%d gap %u:%g\n", r->style[CR_S_DISPLAY], r->style[CR_S_DIRECTION], r->style[CR_S_WRAP], tag, gap);
}
int main(void) {
    show(1, 0); show(1, 1); show(2, 0); show(3, 0); show(4, 1);
    messages = 0; show(1, 0); messages = 1; on = 0; show(1, 0);
    return 0;
}
"""
)
out = run(label)
row = "row 1/0/0 gap 0:4"  # an item of the line after the name: one flex row, no wrap, the row's 4 px gap
icons = "ZWSP<-4 Screen.svg@16:c:23a55aff|centre GlobeEarth.svg@16:c:f0b232ff|centre"  # the text strut first
want = [f"[{icons}] {row}", f"[{icons} she/her 120ms] {row}", "[]", "[]", f"[ZWSP<-4 she/her 120ms] {row}", "[]", "[]"]
assert out is None or out.splitlines() == want, out


def icon_offset(items, base, line=22.0, icon=16.0):
    """Where the icon's middle lands against the name's middle (px, + is lower) for a row of `items` ("strut", "text",
    "icon"), by flex baseline alignment.

    Text is one line tall with its baseline `base` from the top; an svg's baseline is its bottom. The row's baseline
    is its first item's and goes on the name's: with the strut the icon is centred.
    """
    h = {"strut": line, "text": line, "icon": icon}
    b = {"strut": base, "text": base, "icon": icon}
    centre = [i == "icon" and "strut" in items for i in items]
    common = max(b[i] for i, c in zip(items, centre, strict=False) if not c)
    top = [0.0] * len(items)
    for k, (i, c) in enumerate(zip(items, centre, strict=False)):
        if not c:
            top[k] = common - b[i]
    tall = max(top[k] + h[i] for k, i in enumerate(items) if not centre[k])
    tall = max([tall] + [h[i] for i, c in zip(items, centre, strict=False) if c])
    for k, (i, c) in enumerate(zip(items, centre, strict=False)):
        if c:
            top[k] = (tall - h[i]) / 2
    row_top = base - (top[0] + b[items[0]])  # the row's baseline on the name's
    k = items.index("icon")
    return row_top + top[k] + icon / 2 - line / 2


# 0 px off the name's middle whatever the font's baseline; without the strut it would hang on the baseline
for base in (15.0, 16.5, 17.0, 18.0):
    assert icon_offset(["strut", "icon", "text"], base) == 0 and icon_offset(["strut", "icon"], base) == 0, base
    assert icon_offset(["icon"], base) != 0, base
print("chat icons: centred on the name with or without labels after them (0 px)")
