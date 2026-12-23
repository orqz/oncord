# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native
from native_c import NATIVE, defines, function, run

plugins = check_native.native_plugins()
p, mca = plugins["quick_reply"], plugins["message_click_actions"]
assert p["name"] == "QuickReply" and set(p["os"]) == {"linux", "windows", "mac"}
for osname in ("linux", "windows", "mac"):
    a, b = p["os"][osname]["2.0.101989"], mca["os"][osname]["2.0.101989"]
    extra = {k: v for k, v in a["fn"].items() if k not in b["fn"]}
    assert set(extra) == {"QR_LISTEN", "QR_CANCEL", "QR_PLACE", "QR_VIEW"}, osname
    a = dict(a, **{part: {k: v for k, v in a[part].items() if k in b["fn"]} for part in ("fn", "start")})
    assert a == b, f"{osname}: QuickReply and MessageClickActions share chat_pane.h's hooks, so one table"
addr_h = (NATIVE.parent.parent / "plugins" / "quick_reply" / "native.addr.h").read_text(encoding="utf-8")
assert "enum { QR_LISTEN = CP_NFN, QR_CANCEL, QR_PLACE, QR_VIEW, QR_NFN };" in " ".join(addr_h.split())

src = (NATIVE.parent.parent / "plugins" / "quick_reply" / "native.c").read_text(encoding="utf-8")
py = (ROOT / "plugins" / "quick_reply" / "plugin.py").read_text(encoding="utf-8")
assert "RESTART_NEEDED = False" in py and "SETTINGS" not in py
assert "native_on(QR_NAME)" in src and '"up"' in src and '"down"' in src
assert "event[CP_KEY_CMD]" in src and "event[CP_KEY_NOT_CMD]" in src  # Cmd on macOS
assert "RAW(NATIVE_AT(qr_b, QR_CANCEL))" in src and "QR_NFN, CP_NDATA" in src

HARNESS = r"""
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#define CP_HANDLE 32
static int mem_read(void *to, const void *from, size_t n) { memcpy(to, from, n); return 1; }
static uint8_t cp_pane[CP_HANDLE];
static int cp_have_pane = 1;
%(fns)s
static uint64_t slots[1000][2], counts[6] = {1, 1, 0, 0, 0, 1000};
/* one command per argument; each prints nothing but "up", "down", "edit" (from the message given), "past", "shown" */
int main(int argc, char **argv) {
    uint64_t c = (uintptr_t)counts, any = 1;
    counts[4] = (uintptr_t)slots;
    memcpy(cp_pane, &any, 8), memcpy(cp_pane + 8, &c, 8);
    qr_have_x = 1, qr_x = 300;
    long long ms = 10000;
    for (int i = 1; i < argc; i++) {
        char what[8]; long long a = 0, b = 0, d = 0;
        sscanf(argv[i], "%%7[a-z]:%%lld:%%lld:%%lld", what, &a, &b, &d);
        uint64_t entity = 1 | (uint64_t)a << 32;
        if (!strcmp(what, "wait")) ms += a;
        if (!strcmp(what, "place")) {          /* row a at y b, in the list at x d (300) */
            slots[a][0] = slots[a][1] = 1;
            qr_next.entity = entity, qr_next.x = d ? d : 300, qr_next.y = b, qr_next.ms = ms;
            struct qr_row *r = qr_find(entity);
            if (r) qr_place(r, qr_next.x, b, ms);
        }
        if (!strcmp(what, "mine") || !strcmp(what, "their")) {   /* message b drawn in row a */
            slots[a][0] = slots[a][1] = 1;
            qr_drawn(entity, b, *what == 'm', *what != 'm');
        }
        if (!strcmp(what, "gone")) slots[a][1]++;
        if (!strcmp(what, "up") || !strcmp(what, "down")) printf("%%llu ", (unsigned long long)qr_pick(a, *what == 'u', 0));
        if (!strcmp(what, "edit")) printf("%%llu ", (unsigned long long)qr_pick(a, 1, 1));
        if (!strcmp(what, "past")) printf("%%d ", qr_past_newest(a, 0, 0));
        if (!strcmp(what, "shown"))
            for (size_t k = 0; k < qr_nrows; k++) if (qr_shown(&qr_rows[k])) printf("%%llu ", (unsigned long long)qr_rows[k].id);
    }
    return 0;
}
"""
state = src[src.index("// A row of a message list") : src.index("static void *qr_window;")]
FNS = (
    "qr_same_x qr_find qr_add qr_list_at qr_place qr_drawn qr_alive qr_shown qr_can qr_on_screen qr_pick qr_past_newest"
)
pane = (NATIVE / "chat_pane.h").read_text(encoding="utf-8")
code = HARNESS % {
    "fns": "\n".join(
        [defines(src, "QR_ROWS", "QR_LISTS", "QR_GO", "QR_FRAME"), state, function(pane, "cp_handle_ok")]
        + [function(src, f) for f in FNS.split()]
    )
}
if run(code, "wait:1") is None:
    print("QuickReply: table ok; no C compiler, C half skipped")
    sys.exit(0)


def r(*a):
    return run(code, *" ".join(a).split()).strip()


# A channel opens: rows 1..4 show 100 (yours), 200, 300 (yours), 400. Yours have Edit
# in place of Reply, and can be replied to all the same.
OPEN = "place:1:0 mine:1:100 place:2:50 their:2:200 place:3:100 mine:3:300 place:4:150 their:4:400"
AGAIN = "place:1:0 place:2:50 place:3:100 place:4:150"  # laid out again: nothing changed, nothing drawn
assert r(OPEN, "shown") == "100 200 300 400"
assert r(OPEN, "up:0 up:400 up:300 up:200 up:100") == "400 300 200 100 0"
assert r(OPEN, "down:0 down:200 down:300 down:400") == "0 300 400 0"
assert r(OPEN, "edit:0 edit:300 edit:100") == "300 100 0"  # only your own, the newest first
assert r(OPEN, "past:400 past:0 past:50") == "1 0 0"
assert r(OPEN, "up:50") == "400"  # from one not on screen: the newest

STEP = "wait:5000 place:1:0 place:2:50 place:3:100 place:4:150 their:4:400"
assert r(OPEN, STEP, "wait:9000 shown") == "100 200 300 400"
assert r(OPEN, STEP, "up:400 edit:0") == "300 300"

SCROLLED = "place:3:0 place:4:50 place:5:100 their:5:500"
for wait in ("wait:5", "wait:700"):
    assert r(OPEN, wait, SCROLLED, "shown") == "300 400 500", wait
assert r(OPEN, "wait:5", SCROLLED, "wait:5 place:3:0 place:4:50 place:5:100 up:300 edit:300") == "0 0"

# Drawn only to be measured, not placed: not on screen. A new message is measured first, then placed.
assert r(OPEN, "their:9:900 up:0") == "400"
assert r(OPEN, "wait:900 mine:9:900", AGAIN, "place:9:200 up:0 edit:0") == "900 900"

GONE = "gone:1 gone:2 gone:3 gone:4"
assert r(OPEN, "wait:500 place:6:120 their:6:7000", GONE, "shown") == "7000"
assert r(OPEN, "wait:500", GONE, "shown up:0 edit:0 past:400") == "0 0 0"

# A thread beside the chat doesn't mix with it; opening one moves the chat's edge at most.
THREAD = "wait:300 place:7:0:900 their:7:8000 place:8:50:900 mine:8:8001"
assert r(OPEN, THREAD, "shown") == "100 200 300 400"
assert r(OPEN, THREAD, "wait:300 place:7:0:900 place:8:50:900 up:0") == "400"
assert r(OPEN, "wait:300 place:1:0:340 place:2:50:340 place:3:100:340 place:4:150:340 shown") == "100 200 300 400"

# replying and editing are walks of their own, and Escape or Enter ends one
event = " ".join(function(src, "qr_event").split())
assert "edit != qr_edit) qr_target = 0;" in event and '"escape"' in event and '"enter"' in event
# the offset of the window's stack of views, as in QR_VIEW's code on Linux: mov rcx, [rdi+0x2e40]
assert "#define QR_STACK 0x2e30" in src and "v[2] > v[0]" in src
print("QuickReply native ok")
