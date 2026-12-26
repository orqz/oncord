# SPDX-License-Identifier: GPL-3.0-or-later
"""TypingIndicator's channel-row dots: the address tables, the file, and native.c's row code with stand-ins for
Phoenix."""

import os
import pathlib
import sys
import tempfile
import time

os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
import check_native  # noqa: E402
from native_c import NATIVE, defines, function, run  # noqa: E402

from parity_common import ME, P, dispatch, set_setting, turn_on  # noqa: E402

p = check_native.native_plugins()["typing_indicator"]
assert p["name"] == "TypingIndicator" and set(p["os"]) == {"linux", "windows", "mac"}, p["os"]
HOOKS = {"TI_RENDER", "TI_BUILD", "TI_LABEL", "TI_LIST", "TI_ROW", "TI_REVS"}
for osname, extra in (("linux", {"TI_WAIT"}), ("windows", set())):  # Windows ticks with a timer
    t = p["os"][osname]["2.0.101989"]
    assert set(t["fn"]) == HOOKS | {"TI_NOTIFY", "TI_TOUCH", "TI_STYLE"} | extra, (osname, t["fn"])
    assert set(t["start"]) == HOOKS | extra, osname
    assert set(t["data"]) == {"TI_NAME_SITE"}, osname
m = p["os"]["mac"]["2.0.101989"]  # macOS arm64: x8 stubs, and redraw.h's own tick
assert set(m["fn"]) == HOOKS | {"TI_NOTIFY", "TI_TOUCH", "TI_STYLE"} and set(m["data"]) == {"TI_NAME_SITE"}, m

ti = P["TypingIndicator"]
FILE = pathlib.Path(os.environ["XDG_CONFIG_HOME"]) / "oncord" / "native-typing-indicator.txt"


def lines():
    return sorted(FILE.read_text(encoding="utf-8").splitlines()) if FILE.exists() else []


turn_on("TypingIndicator")
dispatch(
    "READY",
    {
        "user": {"id": ME},
        "relationships": [{"id": "66", "type": 2}],
        "user_guild_settings": {"entries": [{"guild_id": "9", "muted": True, "channel_overrides": []}]},
    },
)


def ts(cid, uid, gid="1"):
    dispatch("TYPING_START", {"channel_id": cid, "user_id": uid, "guild_id": gid, "timestamp": int(time.time())})


ts("10", "1")
ts("10", "2")
ts("10", ME)
ts("20", "66")
ts("40", "4", gid="9")
ts("50", "5")
assert lines() == ["10\t2", "50\t1"], lines()
set_setting("TypingIndicator", "includeBlockedUsers", True)
assert lines() == ["10\t2", "20\t1", "50\t1"], lines()
dispatch("MESSAGE_CREATE", {"id": "900", "channel_id": "50", "author": {"id": "5"}, "content": "hi"})
assert lines() == ["10\t2", "20\t1"], lines()
ti.TYPING_FOR = 0.3
ts("70", "7")
assert "70\t1" in lines()
for _ in range(100):
    if "70\t1" not in lines():
        break
    time.sleep(0.02)
assert "70\t1" not in lines() and ("70", "7") not in ti.typing, lines()
assert ti.marked(time.time() + 60) == {}

src = (NATIVE.parent.parent / "plugins" / "typing_indicator" / "native.c").read_text(encoding="utf-8")
addr = (NATIVE.parent.parent / "plugins" / "typing_indicator" / "native.addr.h").read_text(encoding="utf-8")
HARNESS = r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static int on = 1;
#define native_on(n) on
static uintptr_t fake_ra;
#define __builtin_return_address(x) ((void *)fake_ra)
struct cr_table { uint64_t typing; };
#define TI_NAME "TypingIndicator"
static const char *who = "1";
static const char *cr_get(struct cr_table *t, uint64_t id) { return id == t->typing ? who : NULL; }
static int cr_news(struct cr_table *t, uint64_t *seen) { (void)t, (void)seen; return 1; }
static int notified;
static void fake_notify(void *app, uint32_t lo, uint32_t hi) { (void)app; printf("notify %%u\n", lo); notified++; }
static void (*rd_notify)(void *, uint32_t, uint32_t) = fake_notify;
%(defs)s
#define CALL_OUT(f, out, ...) (f)((out), __VA_ARGS__)
%(props)s
typedef void *(*ti_build_fn)(void *out, const uint8_t *props, void *window, void *cx);
typedef void *(*ti_label_fn)(void *out, void *builder, uint64_t *arc, size_t len);
static uintptr_t ti_name_site = 0x1234;
static struct cr_table *ti_table;
static void **ti_cx;
static uint64_t ti_channel;
%(structs)s
static struct ti_row ti_rows[TI_ROWS];
static size_t ti_nstale;
static uint64_t ti_changes;
static struct ti_revs *ti_revs;
static uint32_t ti_list_id[2];
static void *ti_list_app;
static size_t ti_item = (size_t)-1;
static void rd_start(void) {}
struct ti_arc { uint64_t fnv; size_t len; uint64_t *arc; };
static struct ti_arc ti_arcs[TI_ARCS];
static size_t ti_narcs;
static void *fake_label(void *out, void *builder, uint64_t *arc, size_t len) {
    printf("label %%.*s %%llu\n", (int)len, (const char *)(arc + 2), (unsigned long long)arc[0]);
    return out;
}
static ti_label_fn ti_orig_label = fake_label;
static void *ti_label(void *out, void *builder, uint64_t *arc, size_t len);
static void *fake_build(void *out, const uint8_t *props, void *window, void *cx) {
    uint64_t name[2 + 4] = {2, 1};
    memcpy(name + 2, "general", 7);
    fake_ra = 0x1234;
    ti_label(out, NULL, name, 7);
    printf("caller's arc %%llu\n", (unsigned long long)name[0]);
    fake_ra = 0x9999;
    ti_label(out, NULL, name, 7);      /* another call site: untouched */
    return out;
}
static ti_build_fn ti_orig_build = fake_build;
%(slot)s
%(row)s
%(typing)s
%(arc_of)s
%(dotted)s
%(label)s
%(build)s
%(tick)s
/* the other list: a view with the row numbers in it, and rows drawn from a struct */
typedef void *(*ti_list_fn)(void *out, void *list, void *app, size_t i);
typedef void *(*ti_row_fn)(const uint8_t *row, void *a, void *b, void *c, void *d, void *e, void *f);
typedef struct ti_revs *(*ti_revs_fn)(const uint32_t *view, void *app);
static struct { uint8_t before[TI_VIEW_REVS]; struct ti_revs revs; } view;
static uint8_t rows[2][TI_ROW_SIZE];
static struct ti_rev numbers[2] = {{900, 1}, {901, 2}};
static void touch(void *list, const uint64_t *which, size_t n) {
    printf("again %%d %%llu %%zu\n", list == (void *)&view, (unsigned long long)which[0], n);
}
static ti_touch_fn ti_touch = touch;
static struct ti_revs *fake_revs(const uint32_t *v, void *app) { (void)v; (void)app; return &view.revs; }
static ti_revs_fn ti_orig_revs = fake_revs;
static void *fake_row(const uint8_t *row, void *a, void *b, void *c, void *d, void *e, void *f) {
    const uint8_t *name = row + TI_ROW_NAME;
    size_t len = name[0];
    const char *text = (const char *)name + 1;
    if (len >= TI_STATIC) text = *(const char *const *)(name + 8) + (len == TI_SHARED) * 16, len = *(const size_t *)(name + 16);
    printf("row %%.*s copy %%d args %%d\n", (int)len, text, row != rows[0] && row != rows[1],
           a == (void *)1 && b == (void *)2 && c == (void *)3 && d == (void *)4 && e == (void *)5 && f == (void *)6);
    return (void *)7;
}
static ti_row_fn ti_orig_row = fake_row;
static int ti_can_draw = 1;
static void *ti_add_faces(void *node, const char *urls, float wide) { printf("faces %%s from %%.0f\n", urls, wide); return node; }
%(text_row)s
static void *fake_list(void *out, void *list, void *app, size_t i) {
    (void)list, (void)app;
    ti_text_row(rows[i], (void *)1, (void *)2, (void *)3, (void *)4, (void *)5, (void *)6);
    return out;
}
static ti_list_fn ti_orig_list = fake_list;
%(list)s
%(list_revs)s
static void text_rows(struct cr_table *t) {
    const uint32_t id[2] = {61, 5};
    const char *name = "a-channel-name-that-is-long-enough";
    void *app = (void *)0x88;
    view.revs = (struct ti_revs){2, numbers, 2};
    for (uint64_t i = 0; i < 2; i++) {
        uint64_t channel = 700 + i;
        memcpy(rows[i] + TI_ROW_ID, &channel, 8);
    }
    memcpy(rows[0] + TI_ROW_NAME, "\6random", 7);             /* short: in the struct */
    size_t len = strlen(name);
    rows[1][TI_ROW_NAME] = TI_STATIC;
    memcpy(rows[1] + TI_ROW_NAME + 8, &name, 8);
    memcpy(rows[1] + TI_ROW_NAME + 16, &len, 8);
    on = 1;
    t->typing = 1;
    ti_list_revs(id, app);
    ti_list(NULL, NULL, app, 0);
    ti_list(NULL, NULL, app, 1);
    for (uint64_t channel = 700; channel < 703; channel++) {   /* the first, the second, none */
        t->typing = channel;
        ti_tick();
        ti_list_revs(id, app);
        ti_list_revs(id, app);
        for (size_t i = 0; i < 2; i++) ti_list(NULL, NULL, app, i);
    }
    /* pictures: a long name is cut, and without dots a short one stays as it is */
    t->typing = 701, who = "2 a b"; ti_list(NULL, NULL, app, 1);
    who = "0 a"; ti_list(NULL, NULL, app, 1);
    t->typing = 700; ti_list(NULL, NULL, app, 0);
    ti_can_draw = 0; ti_list(NULL, NULL, app, 0);
    ti_can_draw = 1, who = "1";
    printf("own name %%.*s\n", 6, rows[0] + TI_ROW_NAME + 1);
}
int main(void) {
    struct cr_table t = {555};
    ti_table = &t;
    void *app = (void *)0x77;
    uint32_t cx[4] = {0, 0, 41, 0};
    memcpy(cx, &app, sizeof app);
    ti_cx = (void **)cx;
    uint8_t props[0x200] = {0};
    uint64_t id = 555;
    memcpy(props + TI_PROPS_ID, &id, 8);
    ti_build(NULL, props, NULL, NULL);
    printf("rows %%d after build %%llu\n", ti_row(555)->look != 0, (unsigned long long)ti_channel);
    id = 556;                              /* nobody typing there */
    memcpy(props + TI_PROPS_ID, &id, 8);
    cx[2] = 42;
    ti_build(NULL, props, NULL, NULL);
    ti_tick();
    printf("tick1 %%d\n", notified);       /* nothing changed */
    t.typing = 556;                        /* 555 stopped, 556 started */
    ti_tick();
    ti_tick();
    printf("tick2 %%d\n", notified);
    on = 0;
    ti_tick();
    printf("off %%d\n", notified);
    printf("arcs %%zu\n", ti_narcs);
    memset(ti_rows, 0, sizeof ti_rows);
    text_rows(&t);
    return 0;
}
"""
code = HARNESS % {
    "defs": defines(
        src,
        "TI_SHORT",
        "TI_DOTS",
        "TI_ROWS",
        "TI_ARCS",
        "TI_FOREVER",
        "TI_LONG",
        "TI_STATIC",
        "TI_SHARED",
        "TI_NAME_LEFT",
        "TI_DOTS_WIDE",
    ),
    "props": defines(addr, "TI_PROPS_ID", "TI_VIEW_REVS", "TI_ROW_NAME", "TI_ROW_ID", "TI_ROW_SIZE"),
    "structs": src[src.index("struct ti_rev {") : src.index("typedef struct ti_revs *(*ti_revs_fn)")]
    + src[src.index("struct ti_row {") : src.index("static struct ti_row ti_rows[TI_ROWS];")],
    "slot": function(src, "ti_slot"),
    "row": function(src, "ti_row"),
    "typing": function(src, "ti_typing") + "\n" + function(src, "ti_look"),
    "arc_of": function(src, "ti_arc_of"),
    "dotted": function(src, "ti_width") + "\n" + function(src, "ti_dotted"),
    "label": function(src, "ti_label"),
    "build": function(src, "ti_build"),
    "tick": function(src, "ti_tick"),
    "text_row": function(src, "ti_cut")
    + "\n"
    + function(src, "ti_dot_name")
    + "\n"
    + function(src, "ti_faces")
    + "\n"
    + function(src, "ti_text_row"),
    "list": function(src, "ti_list"),
    "list_revs": function(src, "ti_list_revs"),
}
out = run(code)
if out is None:
    print("TypingIndicator: table and file ok; no C compiler, C half skipped")
    sys.exit(0)
got = out.splitlines()
forever = (1 << 62) + 1  # our Arc's count, plus the reference handed to Phoenix
assert got[:4] == [
    f"label general \u2022\u2022\u2022 {forever}",  # 555 is typed in: the name with the dots, our Arc
    "caller's arc 1",  # Phoenix's Arc released once (its caller keeps one)
    "label general 1",  # another call site: untouched
    "rows 1 after build 0",  # the row noted with its dots; the channel unset after
], got
assert got[4:7] == ["label general 2", "caller's arc 2", "label general 2"], got
assert got[7] == "tick1 0", got
assert sorted(got[8:10]) == ["notify 41", "notify 42"] and got[10] == "tick2 2", got  # each changed row once
assert got[11:14] == ["notify 42", "off 3", "arcs 1"], got  # switched off: 556's dots go; one Arc made
long = "a-channel-name-that-is-long-enough"
plain = ["row random copy 0 args 1", f"row {long} copy 0 args 1"]
dots = ["row random \u2022\u2022\u2022 copy 1 args 1", f"row \u2022\u2022\u2022 {long} copy 1 args 1"]
assert got[14:] == [
    *plain,
    "notify 61",  # the first row's channel: the list's view, and that row made again once
    "again 1 0 1",
    dots[0],
    plain[1],
    "notify 61",
    "notify 61",
    "again 1 0 1",
    "again 1 1 1",
    plain[0],
    dots[1],  # a long name's end is cut off, so its dots go in front
    "notify 61",
    "again 1 1 1",
    *plain,
    "row \u2022\u2022\u2022 a-channel-name-tha\u2026 copy 1 args 1",
    "faces a b from 233",
    "row a-channel-name-tha\u2026 copy 1 args 1",
    "faces a from 0",
    "row random copy 1 args 1",
    "faces a from 0",
    dots[0],
    "own name random",  # Phoenix's own row is never written to
], got[14:]
print("TypingIndicator ok")
