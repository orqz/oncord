# SPDX-License-Identifier: GPL-3.0-or-later
"""QuickReply (native.c, on preload/native/chat_pane.h): its address table, which messages count as on
screen, which one a step lands on and when Ctrl+Down closes the reply."""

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
    assert set(extra) == {"QR_LISTEN", "QR_CANCEL", "QR_PLACE", "QR_VIEW", "QR_ALONE", "QR_ALONE_IN"}, osname
    a = dict(a, **{part: {k: v for k, v in a[part].items() if k in b["fn"]} for part in ("fn", "start")})
    assert a == b, f"{osname}: QuickReply and MessageClickActions share chat_pane.h's hooks, so one table"
addr_h = (NATIVE.parent.parent / "plugins" / "quick_reply" / "native.addr.h").read_text(encoding="utf-8")
assert "enum { QR_LISTEN = CP_NFN, QR_CANCEL, QR_PLACE, QR_VIEW, QR_ALONE, QR_ALONE_IN, QR_NFN };" in " ".join(
    addr_h.split()
)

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
    for (int i = 1; i < argc; i++) {
        char what[8]; long long a = 0, b = 0;
        sscanf(argv[i], "%%7[a-z]:%%lld:%%lld", what, &a, &b);
        uint64_t entity = 1 | (uint64_t)a << 32;
        if (!strcmp(what, "frame")) qr_frame++;
        if (!strcmp(what, "place") || !strcmp(what, "alone")) {   /* row a, in the list at x b (300); alone: not by its list */
            slots[a][0] = slots[a][1] = 1, qr_views++;
            qr_next.entity = entity, qr_next.x = b ? b : 300, qr_next.alone = *what == 'a';
            struct qr_row *r = qr_find(entity);
            if (r) qr_place(r, qr_next.x, qr_next.alone);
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
        [defines(src, "QR_ROWS", "QR_LISTS"), state, function(pane, "cp_handle_ok")]
        + [function(src, f) for f in FNS.split()]
    )
}
if run(code, "frame:1") is None:
    print("QuickReply: table ok; no C compiler, C half skipped")
    sys.exit(0)


def r(*a):
    return run(code, *" ".join(a).split()).strip()


# A channel opens: rows 1..4 show 100 (yours), 200, 300 (yours), 400. Yours have Edit in place of Reply, and
# can be replied to all the same.
OPEN = "frame:1 place:1 mine:1:100 place:2 their:2:200 place:3 mine:3:300 place:4 their:4:400"
AGAIN = "frame:1 place:1 place:2 place:3 place:4"  # laid out again: nothing changed, nothing drawn
assert r(OPEN, "shown") == "100 200 300 400"
assert r(OPEN, "up:0 up:400 up:300 up:200 up:100") == "400 300 200 100 0"
assert r(OPEN, "down:0 down:200 down:300 down:400") == "0 300 400 0"
assert r(OPEN, "edit:0 edit:300 edit:100") == "300 100 0"  # only your own, the newest first
assert r(OPEN, "past:400 past:0 past:50") == "1 0 0"
assert r(OPEN, "up:50") == "400"  # from one not on screen: the newest

# From the bottom up, as when a chat opens: the newest are still there. Then once more in the same frame.
UPWARD = "frame:1 place:4 their:4:400 place:3 mine:3:300 place:2 their:2:200 place:1 mine:1:100"
assert r(UPWARD, "up:0 up:400 up:300 up:200") == "400 300 200 100"
assert r(OPEN, "frame:1 place:4 place:3 place:2 place:1 up:0 up:400") == "400 300"
assert r(UPWARD, "place:1 place:2 place:3 place:4 up:0 up:400") == "400 300"

# Only the row that changed is drawn again (the one you reply to). The others stay, also in frames that don't
# lay out the list.
assert r(OPEN, AGAIN, "their:4:400 frame:1 frame:1 shown up:400 edit:0") == "100 200 300 400 300 300"

# A moving sticker: its row is placed and drawn alone, frame after frame.
STICKER = "frame:1 alone:4 their:4:400"
assert r(OPEN, STICKER, STICKER, "shown") == "100 200 300 400"
assert (
    r(OPEN, STICKER, "up:0", STICKER, "up:400", STICKER, "up:300 down:300", STICKER, "past:400") == "400 300 200 400 1"
)
assert r("frame:1 alone:4 their:4:400 shown", OPEN, "shown") == "400 400 100 200 300"  # switched on with the chat open

# Scrolled: rows 1 and 2 left, 5 came in.
SCROLLED = "frame:1 place:3 place:4 place:5 their:5:500"
assert r(OPEN, SCROLLED, "shown") == "300 400 500"
assert r(OPEN, SCROLLED, "frame:1 place:3 place:4 place:5 up:300 edit:300") == "0 0"

# Up and back down with the mouse over row 2, which then leaves it for the chat bar: row 2 is drawn alone.
BACK = "frame:1 place:1 place:2 place:3 frame:1 place:1 place:2 place:3 place:4 frame:1 alone:2 their:2:200"
assert r(OPEN, BACK, "up:0 up:400 up:300 down:200 down:300") == "400 300 200 300 400"
# What scrolled away, was deleted or left with its channel stays gone, also with a sticker moving.
assert r(OPEN, SCROLLED, STICKER, "shown up:0 up:300") == "300 400 500 500 0"
assert r(OPEN, "frame:1 place:1 place:2 place:4", STICKER, "shown up:400") == "100 200 400 200"
assert r(OPEN, "frame:1 place:6 their:6:7000 gone:1 gone:2 gone:3 gone:4 frame:1 alone:6 shown") == "7000"

# 400 is deleted: while it fades out row 3 draws it too, and isn't drawn again after that.
FADES = "frame:1 mine:3:300 their:3:400 place:1 place:2 place:3 "
assert (
    r(OPEN, FADES * 3, "gone:4 frame:1 place:1 place:2 place:3 shown up:0 up:300 edit:0") == "100 200 300 300 200 300"
)

# Drawn only to be measured, not placed: not on screen. A new message is measured first, then placed.
assert r(OPEN, "their:9:900 up:0") == "400"
assert r(OPEN, "mine:9:900", AGAIN, "place:9 up:0 edit:0") == "900 900"

# Another channel: other rows, and Phoenix lets the old ones go, also when nothing is placed (an empty
# channel).
GONE = "gone:1 gone:2 gone:3 gone:4"
assert r(OPEN, "frame:1 place:6 their:6:7000", GONE, "shown") == "7000"
assert r(OPEN, "frame:1", GONE, "shown up:0 edit:0 past:400") == "0 0 0"

# A thread beside the chat doesn't mix with it; opening one moves the chat's edge at most.
THREAD = "frame:1 place:7:900 their:7:8000 place:8:900 mine:8:8001"
assert r(OPEN, THREAD, "shown") == "100 200 300 400"
assert r(OPEN, THREAD, "frame:1 place:7:900 place:8:900 up:0") == "400"
assert r(OPEN, "frame:1 place:1:340 place:2:340 place:3:340 place:4:340 shown") == "100 200 300 400"

# replying and editing are walks of their own, and Escape or Enter ends one
event = " ".join(function(src, "qr_event").split())
assert "edit != qr_edit) qr_target = 0;" in event and '"escape"' in event and '"enter"' in event
# who asked for a row: the return address, against the two whole functions
ALONE = r"""
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#define RAW(p) ((void *)(p))
#define NATIVE_AT(b, i) ((void *)(uintptr_t)(b)->fn[i].addr)
enum { QR_ALONE = 1, QR_ALONE_IN };
static const struct native_build { struct { uint64_t addr; uint32_t len; } fn[3]; } b = {{{0}, {0x1000, 0x230}, {0x9000, 0x240}}}, *qr_b = &b;
"""
MAIN = 'int main(int c, char **v) { for (int i = 1; i < c; i++) printf("%d", qr_alone(strtoull(v[i], 0, 16))); }'
assert run(ALONE + function(src, "qr_alone") + MAIN, *"fff 1000 116d 122f 1230 8fff 90dd 9240 0".split()) == "011100100"
# the offset of the window's stack of views, as in QR_VIEW's code on Linux: mov rcx, [rdi+0x2e40]
assert "#define QR_STACK 0x2e30" in src and "v[2] > v[0]" in src
print("QuickReply native ok")
