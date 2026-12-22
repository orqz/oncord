# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native
from native_c import NATIVE, defines, function, run

p = check_native.native_plugins()["message_click_actions"]
assert p["name"] == "MessageClickActions" and set(p["os"]) == {"linux", "windows", "mac"}
HOOKS = {"CP_DISPATCH", "CP_ROW", "CP_TOOLBAR"}
for osname, tables in p["os"].items():
    t = tables["2.0.101989"]
    assert set(t["fn"]) == HOOKS | {"CP_DROP", "CP_REPLY", "CP_EDIT", "CP_ERR_DROP"}, osname
    assert set(t["start"]) == HOOKS, osname
    assert set(t["data"]) == {"CP_PANE_TYPE", "CP_ROW_TYPE"} and not t["patch"], osname
lx, win, mac = (p["os"][o]["2.0.101989"] for o in ("linux", "windows", "mac"))
for key in ("CP_PANE_TYPE", "CP_ROW_TYPE"):  # one TypeId, every build
    assert lx["data"][key][2] == win["data"][key][2] == mac["data"][key][2], key
assert all(len(b) == 16 for b in mac["start"].values())  # arm64: four whole instructions

pane = (NATIVE / "chat_pane.h").read_text(encoding="utf-8")
src = (NATIVE.parent.parent / "plugins" / "message_click_actions" / "native.c").read_text(encoding="utf-8")
py = (ROOT / "plugins" / "message_click_actions" / "plugin.py").read_text(encoding="utf-8")
assert "RESTART_NEEDED = False" in py and "ENABLED_BY_DEFAULT = False" in py
for key, default in (("enableDoubleClickToEdit", "1"), ("enableDoubleClickToReply", "1"), ("requireModifier", "0")):
    assert f'"{key}"' in py and f'"{key}", {default})' in src, key
assert "native_on(MCA_NAME)" in src and "delete" not in src.split("#include")[1].lower()
# the stubs keep every argument register and return (1, 0) when an event is taken
for abi, regs in (("NATIVE_WINDOWS", ("rcx", "rdx", "r8", "r9")), ("#else", ("rdi", "rsi", "rdx", "rcx", "r8", "r9"))):
    part = (
        pane.split(abi, 1)[1].split("#endif", 1)[0]
        if abi != "#else"
        else pane.split("__asm__(", 2)[2].split(");", 1)[0]
    )
    for r in regs:
        assert f"push %{r}" in part and f"pop %{r}" in part, (abi, r)
    assert "mov $1, %eax" in part and "xor %edx, %edx" in part and "jmp *oncord_cp_orig_dispatch(%rip)" in part
# arm64: x0-x8 kept, (1, 0) in x0/x1, the trampoline authenticated on arm64e
arm = pane.split("#elif NATIVE_MAC", 1)[1].split("void oncord_cp_dispatch_stub", 1)[0]
for pair in ("x0, x1", "x2, x3", "x4, x5", "x6, x7"):
    assert f"stp {pair}" in arm and f"ldp {pair}" in arm, pair
assert "str x8" in arm and "ldr x8" in arm and "bl _oncord_cp_event" in arm
assert "mov x0, #1" in arm and "mov x1, #0" in arm and "braaz x16" in arm and "br x16" in arm
assert "CP_MOUSE_CMD" in src and "#define CP_MOUSE_CMD (NATIVE_MAC ? CP_MOUSE_PLATFORM : CP_MOUSE_CTRL)" in pane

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
static char state_path[512];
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
static int cp_have_pane;
struct cp_seen { uint64_t id; long long when; uint8_t edit, reply; };
static struct cp_seen cp_seen[CP_SEEN];
static size_t cp_nseen;
static int mca_edit = 1, mca_reply = 1, mca_modifier = 0;
%(fns)s
static uint64_t counts[6] = {1, 3, 0, 0, 0x1000, 40};   // strong, weak, lock, -, slots, len
static void put(uint8_t *h, uint64_t id, uint64_t weak) { memcpy(h, &id, 8); memcpy(h + 8, &weak, 8); memcpy(h + 16, TYPE_PANE, 16); }
__attribute__((noinline)) static int nested(int depth) { return depth ? nested(depth - 1) + 0 : cp_find_pane(); }
static void type_of(uint8_t out[16], const void *self) { memcpy(out, ((const uint8_t *)self)[-1] ? TYPE_ROW : TYPE_PANE, 16); }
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
    if (!strcmp(what, "seen")) {
        for (uint64_t i = 1; i <= CP_SEEN + 10; i++) cp_remember(i * 10, i & 1, 1, (long long)i);
        cp_remember(5000, 1, 0, 9999);   // already there: updated, not added
        uint64_t lo = ~0ull; int has5000 = 0;
        for (size_t i = 0; i < cp_nseen; i++) { if (cp_seen[i].id < lo) lo = cp_seen[i].id; if (cp_seen[i].id == 5000) has5000 = cp_seen[i].edit && !cp_seen[i].reply; }
        printf("%%zu %%llu %%d\n", cp_nseen, (unsigned long long)lo, has5000);
        return 0;
    }
    if (!strcmp(what, "decide")) {
        mca_edit = atoi(argv[2]); mca_reply = atoi(argv[3]); mca_modifier = atoi(argv[4]);
        printf("%%d\n", mca_decide(atoi(argv[5]), atoi(argv[6]), atoi(argv[7])));
        return 0;
    }
    if (!strcmp(what, "setting")) {
        snprintf(state_path, sizeof state_path, "%%s", argv[2]);
        printf("%%d\n", cp_read_setting("MessageClickActions", argv[3], atoi(argv[4])));
        return 0;
    }
    return 1;
}
"""
code = HARNESS % {
    "defs": defines(pane, "CP_HANDLE", "CP_SCAN", "CP_SEEN", "CP_ROW_RC", "CP_ROW_VT", "CP_PROPS_ID")
    + "\nenum { CP_PANE_TYPE, CP_ROW_TYPE };\nenum { CP_CMD_REPLY, CP_CMD_EDIT };",
    "fns": "\n".join(
        [function(pane, f) for f in ("cp_read_setting", "cp_remember", "cp_row_props", "cp_handle_ok")]
        + [function(pane, "cp_find_pane"), function(src, "mca_decide")]
    ),
}
if run(code, "ok", "1", "live") is None:
    print("MessageClickActions: table ok; no C compiler, C half skipped")
    sys.exit(0)


def r(*a):
    return run(code, *a).strip()


# a handle: an id whose slot (high half) the live counts cover
assert r("ok", hex((5 << 32) | 1), "live") == "1"
assert r("ok", hex(41 << 32), "live") == "0"  # slot past the slots' length
assert r("ok", "0", "live") == "0"  # no id
assert r("ok", "1", "0") == "0" and r("ok", "1", "0xffffffffffffffff") == "0" and r("ok", "1", "0x1003") == "0"
# found up the stack, past a stale copy; none there: none
assert r("find", "put") == "1 1 500000007"
assert r("find") == "0 0 0"
# a row's props only when the type is MessageRow's props'
assert r("props", "row") == "1234 1"
assert r("props", "other") == "0 1"
assert r("seen") == "512 110 1"
# a double click: edit (1) on your own, reply (0) on others', -1 for nothing
assert r("decide", 1, 1, 0, 1, 1, 0) == "1"
assert r("decide", 1, 1, 0, 0, 1, 0) == "0"
assert r("decide", 0, 1, 0, 1, 1, 0) == "-1"  # editing off: your own does nothing (no reply instead)
assert r("decide", 1, 0, 0, 0, 1, 0) == "-1"
assert r("decide", 1, 1, 0, 0, 0, 0) == "-1"  # neither shown (a system message)
assert r("decide", 1, 1, 1, 1, 1, 0) == "-1" and r("decide", 1, 1, 1, 1, 1, 1) == "1"
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    st = pathlib.Path(d) / "native-state.txt"
    assert r("setting", st, "requireModifier", 0) == "0"  # no file: the default
    st.write_text(
        "MessageClickActions\t1\tx\n%MessageClickActions\trequireModifier\tbool\t1\tRequire\tdesc\t\n"
        "%MessageClickActions\tenableDoubleClickToEdit\tbool\t0\tEdit\tdesc\t\n%Other\trequireModifier\tbool\t0\n"
    )
    assert r("setting", st, "requireModifier", 0) == "1"
    assert r("setting", st, "enableDoubleClickToEdit", 1) == "0"
    assert r("setting", st, "enableDoubleClickToReply", 1) == "1"
print("MessageClickActions native ok")
