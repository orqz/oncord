# SPDX-License-Identifier: GPL-3.0-or-later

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
for osname, extra in (("linux", {"TI_WAIT"}), ("windows", set())):  # Windows ticks with a timer
    t = p["os"][osname]["2.0.101989"]
    assert set(t["fn"]) == {"TI_RENDER", "TI_BUILD", "TI_LABEL", "TI_NOTIFY"} | extra, (osname, t["fn"])
    assert set(t["start"]) == {"TI_RENDER", "TI_BUILD", "TI_LABEL"} | extra, osname
    assert set(t["data"]) == {"TI_NAME_SITE"}, osname
m = p["os"]["mac"]["2.0.101989"]  # macOS arm64: x8 stubs, and redraw.h's own tick
assert set(m["fn"]) == {"TI_RENDER", "TI_BUILD", "TI_LABEL", "TI_NOTIFY"} and set(m["data"]) == {"TI_NAME_SITE"}, m

ti = P["TypingIndicator"]
opts = dict(ti.SETTINGS.defs["indicatorMode"]["options"])
assert set(opts) == {ti.DOTS | ti.AVATARS, ti.DOTS} and not any(
    "face" in v.lower() or "avatar" in v.lower() for v in opts.values()
)
assert ti.NATIVE is True and ti.RESTART_NEEDED is False and ti.ENABLED_BY_DEFAULT is False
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
ts("10", ME)  # you
ts("20", "66")  # blocked
ts("40", "4", gid="9")  # muted server
ts("50", "5")
assert lines() == ["10\t2", "50\t1"], lines()
set_setting("TypingIndicator", "includeBlockedUsers", True)
assert lines() == ["10\t2", "20\t1", "50\t1"], lines()
dispatch("MESSAGE_CREATE", {"id": "900", "channel_id": "50", "author": {"id": "5"}, "content": "hi"})
assert lines() == ["10\t2", "20\t1"], lines()
# the file is rewritten when TYPING_FOR seconds are over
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
assert "native_on(TI_NAME)" in src and '#define TI_NAME "TypingIndicator"' in src
HARNESS = r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static int on = 1;
#define native_on(n) on
static uintptr_t fake_ra;
#define __builtin_return_address(x) ((void *)fake_ra)
struct cr_entry { uint64_t id; const char *text; };
struct cr_table { struct cr_entry *slots; size_t mask; };
static size_t cr_slot(uint64_t id, size_t mask) { return (size_t)((id * 0x9e3779b97f4a7c15ull) >> 17) & mask; }
static void cr_reload(struct cr_table *t) { (void)t; }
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
struct ti_row { uint64_t channel; void *app; uint32_t lo, hi; uint8_t dots; };
static struct ti_row ti_rows[TI_ROWS];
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
int main(void) {
    struct cr_entry slots[8] = {{0}};
    struct cr_table t = {slots, 7};
    ti_table = &t;
    uint64_t typing_in = 555;
    slots[cr_slot(typing_in, 7)] = (struct cr_entry){typing_in, "2"};
    void *app = (void *)0x77;
    uint32_t cx[4] = {0, 0, 41, 0};
    memcpy(cx, &app, sizeof app);
    ti_cx = (void **)cx;
    uint8_t props[0x200] = {0};
    uint64_t id = 555;
    memcpy(props + TI_PROPS_ID, &id, 8);
    ti_build(NULL, props, NULL, NULL);
    printf("rows %%d after build %%llu\n", ti_row(555)->dots, (unsigned long long)ti_channel);
    id = 556;                              /* nobody typing there */
    memcpy(props + TI_PROPS_ID, &id, 8);
    cx[2] = 42;
    ti_build(NULL, props, NULL, NULL);
    ti_tick();
    printf("tick1 %%d\n", notified);       /* nothing changed */
    slots[cr_slot(typing_in, 7)].id = 0;   /* 555 stopped */
    slots[cr_slot(556, 7)] = (struct cr_entry){556, "1"};   /* 556 started */
    ti_tick();
    ti_tick();
    printf("tick2 %%d\n", notified);
    on = 0;
    ti_tick();
    printf("off %%d\n", notified);
    printf("arcs %%zu\n", ti_narcs);
    return 0;
}
"""
code = HARNESS % {
    "defs": defines(src, "TI_NAME", "TI_DOTS", "TI_ROWS", "TI_ARCS", "TI_FOREVER"),
    "props": defines(addr, "TI_PROPS_ID"),
    "slot": function(src, "ti_slot"),
    "row": function(src, "ti_row"),
    "typing": function(src, "ti_typing"),
    "arc_of": function(src, "ti_arc_of"),
    "dotted": function(src, "ti_dotted"),
    "label": function(src, "ti_label"),
    "build": function(src, "ti_build"),
    "tick": function(src, "ti_tick"),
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
assert got[4:7] == ["label general 2", "caller's arc 2", "label general 2"], got  # 556: nobody typing
assert got[7] == "tick1 0", got  # nothing changed: no redraw
assert sorted(got[8:10]) == ["notify 41", "notify 42"] and got[10] == "tick2 2", got  # each changed row once
assert got[11:] == ["notify 42", "off 3", "arcs 1"], got  # switched off: 556's dots go; one Arc made
print("TypingIndicator ok")
