# SPDX-License-Identifier: GPL-3.0-or-later
"""MessageClickActions: the address table and dispatch stubs on every OS, and the C with stand-ins for Phoenix."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native
from native_c import NATIVE, defines, function, run

p = check_native.native_plugins()["message_click_actions"]
assert p["name"] == "MessageClickActions" and set(p["os"]) == {"linux", "windows", "mac"}
HOOKS = {"CP_DISPATCH", "CP_ROW", "CP_TOOLBAR"}
BOXES = ("TEXT_NEW", "TEXT_INTO_ANY", "STYLE_DEBUG", "NODE_STYLE", "NODE_DATA", "NODE_RARE", "IS_OVER")
panel = check_native.native_plugins()["account_panel_server_profile"]["os"]
for osname, tables in p["os"].items():
    t = tables["2.0.101989"]
    assert set(t["fn"]) == HOOKS | {"CP_DROP", "CP_REPLY", "CP_EDIT", "CP_ERR_DROP"} | {f"MCA_{x}" for x in BOXES}, (
        osname
    )
    for build, table in tables.items():  # mouse.h's rows, as AccountPanelServerProfile has them
        for x in BOXES:
            assert table["fn"][f"MCA_{x}"] == panel[osname][build]["fn"][f"AP_{x}"], (osname, build, x)
    assert set(t["start"]) == HOOKS, osname
    assert set(t["data"]) == {"CP_PANE_TYPE", "CP_ROW_TYPE"} and not t["patch"], osname
lx, win, mac = (p["os"][o]["2.0.101989"] for o in ("linux", "windows", "mac"))
for key in ("CP_PANE_TYPE", "CP_ROW_TYPE"):  # one TypeId, every build
    assert lx["data"][key][2] == win["data"][key][2] == mac["data"][key][2], key
assert all(len(b) == 16 for b in mac["start"].values())  # arm64: four whole instructions

pane = (NATIVE / "chat_pane.h").read_text(encoding="utf-8")
src = (NATIVE.parent.parent / "plugins" / "message_click_actions" / "native.c").read_text(encoding="utf-8")
py = (ROOT / "plugins" / "message_click_actions" / "plugin.py").read_text(encoding="utf-8")
for key, default in (("enableDoubleClickToEdit", "1"), ("enableDoubleClickToReply", "1"), ("requireModifier", "0")):
    assert f'"{key}"' in py and f'"{key}", {default})' in src, key
# the stubs keep every argument register; they return (1, 0) for CP_TAKE and (0, 1) for CP_SWALLOW
for abi, regs in (("NATIVE_WINDOWS", ("rcx", "rdx", "r8", "r9")), ("#else", ("rdi", "rsi", "rdx", "rcx", "r8", "r9"))):
    part = (
        pane.split(abi, 1)[1].split("#endif", 1)[0]
        if abi != "#else"
        else pane.split("__asm__(", 2)[2].split(");", 1)[0]
    )
    for r in regs:
        assert f"push %{r}" in part and f"pop %{r}" in part, (abi, r)
    assert (
        "mov $1, %eax" in part
        and "lea -1(%rax), %edx" in part
        and "sub %edx, %eax" in part
        and "jmp *oncord_cp_orig_dispatch(%rip)" in part
    )
# arm64: x0-x8 kept, (1, 0) in x0/x1, the trampoline authenticated on arm64e
arm = pane.split("#elif NATIVE_MAC", 1)[1].split("void oncord_cp_dispatch_stub", 1)[0]
for pair in ("x0, x1", "x2, x3", "x4, x5", "x6, x7"):
    assert f"stp {pair}" in arm and f"ldp {pair}" in arm, pair
assert "str x8" in arm and "ldr x8" in arm and "bl _oncord_cp_event" in arm
assert "sub w1, w9, #1" in arm and "eor w0, w1, #1" in arm and "braaz x16" in arm and "br x16" in arm

HARNESS = r"""
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#define LOG(...) ((void)0)
#define CP_ABI
#define NATIVE_MAC 0
#define CODE(p) ((void *)(p))
static uintptr_t stack_top;   /* reads past main's frame: unreadable, as mem_read says for unmapped memory */
static int mem_read(void *out, const void *p, size_t n) { uintptr_t a = (uintptr_t)p; if (a < 4096 || (stack_top && a < stack_top + (1 << 22) && a + n > stack_top)) return 0; memcpy(out, p, n); return 1; }
static const uint8_t TYPE_PANE[16] = {0x51, 0x75, 0x1a, 0x87, 0x62, 0x99, 0x7a, 0x93, 0x4c, 0x88, 0xfd, 0xdf, 0x59, 0x87, 0x59, 0xc3};
static const uint8_t TYPE_ROW[16] = {0x53, 0x65, 0xee, 0xe8, 0x5c, 0x2f, 0x99, 0x87, 0xa0, 0x5f, 0x33, 0x43, 0x23, 0xb6, 0x22, 0xe3};
struct native_build { int x; };
static const struct native_build B, *cp_b __attribute__((unused)) = &B;
#define NATIVE_DATA(b, i) ((i) == 0 ? TYPE_PANE : TYPE_ROW)
typedef void (CP_ABI *cp_type_fn)(uint8_t out[16], const void *self);
static void cp_type_of(uintptr_t fn, uint8_t out[16], const void *self) { ((cp_type_fn)CODE(fn))(out, self); }
%(defs)s
static uint8_t cp_pane[CP_HANDLE];
static void (*cp_on_pane)(void);
static int cp_have_pane;
static int mca_edit = 1, mca_reply = 1, mca_modifier = 0;
%(fns)s
static uint64_t counts[6] = {1, 3, 0, 0, 0x1000, 40};   // strong, weak, lock, -, slots, len
static void put(uint8_t *h, uint64_t id, uint64_t weak) { memcpy(h, &id, 8); memcpy(h + 8, &weak, 8); memcpy(h + 16, TYPE_PANE, 16); }
__attribute__((noinline)) static int nested(int depth) { return depth ? nested(depth - 1) + 0 : cp_find_pane(); }
static void type_of(uint8_t out[16], const void *self) { memcpy(out, ((const uint8_t *)self)[-1] ? TYPE_ROW : TYPE_PANE, 16); }
// Phoenix: one box is under the mouse, or none (a window above it, another page)
struct ms_event { int kind, over; };
enum { MS_DOWN, MS_MOVE };
#define native_on(name) 1
#define native_setting_on(name, key, fallback) (fallback)
static int under, moves;
static void phoenix(void *window, void *event, void *app);
static void *oncord_cp_orig_dispatch = (void *)phoenix;
static uint64_t ran;
static int cp_run(int cmd, uint64_t message, void *window, void *app) { (void)window, (void)app; ran = message * 10 + (uint64_t)cmd; return 1; }
%(clicks)s
static void phoenix(void *window, void *event, void *app) {
    (void)window, (void)app;
    float at[2];
    memcpy(at, (uint8_t *)event + MCA_MOVE_AT, sizeof at);
    moves += *(uint32_t *)event == CP_TAG_MOUSE_MOVE && at[0] == 30 && at[1] == 40;
    for (int i = 1; i <= 3; i++) mca_heard(i, &(struct ms_event){MS_MOVE, i == under});
}
static int press(uint64_t clicks) {
    uint8_t ev[0x20] __attribute__((aligned(8))) = {0};
    uint32_t tag = CP_TAG_MOUSE_DOWN;
    float at[2] = {30, 40};
    memcpy(ev, &tag, 4), memcpy(ev + CP_MOUSE_AT, at, 8), memcpy(ev + CP_MOUSE_CLICKS, &clicks, 8);
    ev[CP_MOUSE_BUTTON] = CP_LEFT;
    ran = 0;
    return mca_event(NULL, ev, NULL);
}
static int open_now;
static int window_now(void) { return open_now; }
int main(int argc, char **argv) {
    const char *what = argv[1];
    if (!strcmp(what, "ok")) {
        uint8_t h[32];
        uint64_t id = strtoull(argv[2], NULL, 0);
        uint64_t weak = !strcmp(argv[3], "live") ? (uint64_t)(uintptr_t)counts : strtoull(argv[3], NULL, 0);
        put(h, id, weak);
        printf("%%d\n", cp_handle_ok(h));
        return 0;
    }
    if (!strcmp(what, "find")) {
        volatile uint8_t frame[4096];
        stack_top = (uintptr_t)(&frame[4095]) + 256;
        memset((uint8_t *)frame, 0, sizeof frame);
        uint8_t decoy[32]; put(decoy, 1ull << 32, 8);   // a stale copy: no live counts
        memcpy((uint8_t *)frame + 64, decoy, 32);
        if (argc > 2) put((uint8_t *)frame + 2048, (5ull << 32) | 7, (uint64_t)(uintptr_t)counts);
        int r = nested(3);
        uint64_t got; memcpy(&got, cp_pane, 8);
        printf("%%d %%d %%llx\n", r, cp_have_pane, (unsigned long long)got);
        return 0;
    }
    if (!strcmp(what, "props")) {
        // a row: Rc<dyn Any> at +0x228 / +0x230, the value 16 bytes into the Rc (align 8)
        static uint8_t rc[0x100] __attribute__((aligned(16)));
        uintptr_t vt[4] = {0, 0x70, 8, (uintptr_t)type_of};
        uint8_t row[0x240] = {0};
        uint8_t *rcp = rc; uintptr_t *vtp = vt;
        memcpy(row + 0x228, &rcp, 8); memcpy(row + 0x230, &vtp, 8);
        rc[15] = !strcmp(argv[2], "row");
        uint64_t id = 1234; memcpy(rc + 16 + CP_PROPS_ID, &id, 8);
        const uint8_t *pp = cp_row_props(row);
        uint64_t got = 0; if (pp) memcpy(&got, pp + CP_PROPS_ID, 8);
        vt[2] = 3;   // not a power of two: refused before any call
        printf("%%llu %%d\n", (unsigned long long)got, cp_row_props(row) == NULL);
        return 0;
    }
    if (!strcmp(what, "second")) {
        // a press: its button, how often it was clicked, ms since our button
        uint8_t ev[0x20] = {0};
        uint32_t tag = CP_TAG_MOUSE_DOWN;
        uint64_t clicks = strtoull(argv[3], 0, 0);
        memcpy(ev, &tag, 4); memcpy(ev + CP_MOUSE_CLICKS, &clicks, 8);
        ev[CP_MOUSE_BUTTON] = (uint8_t)atoi(argv[2]);
        int none = cp_second_half(ev, 100);
        cp_clicked_ours = 9000;
        printf("%%d %%d\n", none, cp_second_half(ev, 9000 + atoi(argv[4])));
        return 0;
    }
    if (!strcmp(what, "row")) {
        uint8_t ev[0x20] __attribute__((aligned(8))) = {0};
        uint32_t tag = CP_TAG_MOUSE_MOVE;
        if (press(2)) return 1;   // no move yet
        memcpy(ev, &tag, 4);
        if (mca_event(NULL, ev, NULL)) return 1;
        // your own message, someone else's, a system message
        if (mca_place(71, 1, 1) != 1 || mca_place(72, 0, 1) != 2 || mca_place(73, 0, 0) != 3 || mca_place(71, 1, 1) != 1) return 1;
        for (under = 0; under <= 3; under++) {
            int took = press(2);
            printf("%%d:%%llu ", took, (unsigned long long)ran);
        }
        under = 1;
        printf("%%d ", press(1));
        printf("%%d ", moves);
        // its place went to another row, while Phoenix still shows it as it was drawn
        for (uint64_t id = 1000; id < 1000 + MCA_ROWS; id++) mca_place(id, 1, 1);
        printf("%%d\n", press(2));
        return 0;
    }
    if (!strcmp(what, "window")) {
        // for each press: how often it was clicked, which window of ours is open
        uint8_t ev[0x20] = {0};
        uint32_t tag = CP_TAG_MOUSE_DOWN;
        memcpy(ev, &tag, 4);
        ev[CP_MOUSE_BUTTON] = CP_LEFT;
        cp_window = window_now;
        for (int i = 2; i + 1 < argc; i += 2) {
            uint64_t clicks = strtoull(argv[i], 0, 0);
            memcpy(ev + CP_MOUSE_CLICKS, &clicks, 8);
            open_now = atoi(argv[i + 1]);
            printf("%%d", cp_second_half(ev, 100000));
        }
        puts("");
        return 0;
    }
    if (!strcmp(what, "decide")) {
        mca_edit = atoi(argv[2]); mca_reply = atoi(argv[3]); mca_modifier = atoi(argv[4]);
        printf("%%d\n", mca_decide(atoi(argv[5]), atoi(argv[6]), atoi(argv[7])));
        return 0;
    }
    return 1;
}
"""
code = HARNESS % {
    "defs": defines(
        pane,
        "CP_HANDLE",
        "CP_SCAN",
        "CP_ROW_RC",
        "CP_ROW_VT",
        "CP_PROPS_ID",
        "CP_TAG_MOUSE_DOWN",
        "CP_TAG_MOUSE_MOVE",
        "CP_MOUSE_AT",
        "CP_MOUSE_CMD",
        "CP_MOUSE_CTRL",
        "CP_MOUSE_PLATFORM",
        "CP_MOUSE_SHIFT",
        "CP_MOUSE_CLICKS",
        "CP_MOUSE_BUTTON",
        "CP_LEFT",
        "CP_DOUBLE_MS",
    )
    + "\nenum { CP_PANE_TYPE, CP_ROW_TYPE };\nenum { CP_CMD_REPLY, CP_CMD_EDIT };",
    "fns": "\n".join(
        [
            "static long long cp_clicked_ours = -CP_DOUBLE_MS;",
            "static int (*cp_window)(void);",
            function(pane, "cp_second_half"),
        ]
        + [function(pane, f) for f in ("cp_row_props", "cp_handle_ok")]
        + [function(pane, "cp_find_pane"), function(src, "mca_decide")]
    ),
    "clicks": defines(src, "MCA_NAME", "MCA_MOVE_AT", "MCA_MOVE_END", "MCA_ROWS")
    + "\n"
    + src[src.index("static struct {") : src.index("static int mca_edit")]
    + "\n".join(function(src, f) for f in ("mca_settings", "mca_place", "mca_heard", "mca_at", "mca_event")),
}
if run(code, "ok", "1", "live") is None:
    print("MessageClickActions: table ok; no C compiler, C half skipped")
    sys.exit(0)


def r(*a):
    return run(code, *a).strip()


# a handle: an id whose slot (high half) the live counts cover
assert r("ok", hex((5 << 32) | 1), "live") == "1"
assert r("ok", hex(41 << 32), "live") == "0"  # slot past the slots' length
assert r("ok", "0", "live") == "0"
assert r("ok", "1", "0") == "0" and r("ok", "1", "0xffffffffffffffff") == "0" and r("ok", "1", "0x1003") == "0"
assert r("find", "put") == "1 1 500000007"
assert r("find") == "0 0 0"
assert r("props", "row") == "1234 1"
assert r("props", "other") == "0 1"
# a double click: edit (1) on your own, reply (0) on others', -1 for nothing
assert r("decide", 1, 1, 0, 1, 1, 0) == "1"
assert r("decide", 1, 1, 0, 0, 1, 0) == "0"
assert r("decide", 0, 1, 0, 1, 1, 0) == "-1"
assert r("decide", 1, 0, 0, 0, 1, 0) == "-1"
assert r("decide", 1, 1, 0, 0, 0, 0) == "-1"
assert r("decide", 1, 1, 1, 1, 1, 0) == "-1" and r("decide", 1, 1, 1, 1, 1, 1) == "1"
assert r("row") == "0:0 1:711 1:720 0:0 0 4 0"
assert r("second", 2, 2, 200) == "0 1"
assert r("second", 2, 1, 200) == "0 0" and r("second", 2, 2, 600) == "0 0" and r("second", 3, 2, 200) == "0 0"
assert r("window", 1, 1, 2, 0, 3, 0, 1, 0, 2, 0) == "01100", "closed by the first half: Send"
assert r("window", 1, 0, 2, 1, 1, 1, 2, 1) == "0100", "opened by it: a click beside it would close it"
assert r("window", 1, 2, 2, 3) == "01", "a question took the dialog's place"
assert r("window", 1, 1, 1, 0) == "00", "a click elsewhere is Discord's at once"
print("MessageClickActions native ok")
