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
    assert set(extra) == {"QR_LISTEN", "QR_CANCEL"}, osname
    a = dict(a, fn={k: v for k, v in a["fn"].items() if k in b["fn"]})
    assert a == b, f"{osname}: QuickReply and MessageClickActions share chat_pane.h's hooks, so one table"
addr_h = (NATIVE.parent.parent / "plugins" / "quick_reply" / "native.addr.h").read_text(encoding="utf-8")
assert "enum { QR_LISTEN = CP_NFN, QR_CANCEL, QR_NFN };" in " ".join(addr_h.split())

src = (NATIVE.parent.parent / "plugins" / "quick_reply" / "native.c").read_text(encoding="utf-8")
py = (ROOT / "plugins" / "quick_reply" / "plugin.py").read_text(encoding="utf-8")
assert "RESTART_NEEDED = False" in py and "ENABLED_BY_DEFAULT = False" in py and "SETTINGS" not in py
assert "native_on(QR_NAME)" in src and '"up"' in src and '"down"' in src
assert "event[CP_KEY_CMD]" in src and "event[CP_KEY_NOT_CMD]" in src  # Cmd on macOS
assert "RAW(NATIVE_AT(qr_b, QR_CANCEL))" in src and "QR_NFN, CP_NDATA" in src

HARNESS = r"""
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
struct cp_seen { uint64_t id; long long when; uint8_t edit, reply; };
%(defs)s
%(fns)s
/* on screen (drawn at 10000..10500): 100 mine, 200, 300 mine, 400; 50 was drawn long before (another channel) */
static const struct cp_seen S[] = {{100, 10000, 1, 1}, {200, 10100, 0, 1}, {300, 10200, 1, 1}, {400, 10500, 0, 1},
                                   {50, 1000, 1, 1}, {600, 5000, 0, 1}, {350, 10300, 0, 0}};
int main(int argc, char **argv) {
    if (argc > 4) { printf("%%d\n", qr_past_newest(S, sizeof S / sizeof *S, strtoull(argv[1], NULL, 10), atoi(argv[2]), atoi(argv[3]))); return 0; }
    printf("%%llu\n", (unsigned long long)qr_pick(S, sizeof S / sizeof *S, strtoull(argv[1], NULL, 10), atoi(argv[2]), atoi(argv[3])));
    return 0;
}
"""
FNS = function(src, "qr_can") + "\n" + function(src, "qr_pick") + "\n" + function(src, "qr_past_newest")
code = HARNESS % {"defs": defines(src, "QR_FRESH"), "fns": FNS}
if run(code, "0", "1", "0") is None:
    print("QuickReply: table ok; no C compiler, C half skipped")
    sys.exit(0)


def r(*a):
    return run(code, *a).strip()


assert r(0, 1, 0) == "400" and r(400, 1, 0) == "300" and r(300, 1, 0) == "200" and r(200, 1, 0) == "100"
assert r(100, 1, 0) == "0"
assert r(0, 0, 0) == "0"
assert r(200, 0, 0) == "300" and r(300, 0, 0) == "400" and r(400, 0, 0) == "0"
assert r(350, 1, 0) == "300"
assert r(600, 1, 0) == "400"
assert r(0, 1, 1) == "300" and r(300, 1, 1) == "100" and r(100, 0, 1) == "300" and r(300, 0, 1) == "0"
assert r(400, 0, 0, "past") == "1" and r(300, 0, 0, "past") == "1"
assert r(0, 0, 0, "past") == "0" and r(600, 0, 0, "past") == "0"
assert r(400, 0, 1, "past") == "0" and r(400, 1, 0, "past") == "0"

OWN = HARNESS.replace(
    "{{100, 10000, 1, 1}, {200, 10100, 0, 1}, {300, 10200, 1, 1}, {400, 10500, 0, 1},",
    "{{100, 10000, 1, 0}, {200, 10100, 0, 1}, {300, 10200, 1, 0}, {400, 10500, 1, 0},",
)
assert OWN != HARNESS
own = OWN % {"defs": defines(src, "QR_FRESH"), "fns": FNS}


def o(*a):
    return run(own, *a).strip()


assert o(0, 1, 0) == "400" and o(400, 1, 0) == "300" and o(300, 1, 0) == "200" and o(200, 1, 0) == "100"
assert o(100, 0, 0) == "200" and o(300, 0, 0) == "400"
assert o(0, 1, 1) == "400" and o(400, 1, 1) == "300" and o(300, 1, 1) == "100"
assert o(350, 1, 0) == "300"
print("QuickReply native ok")
