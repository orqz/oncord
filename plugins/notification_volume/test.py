# SPDX-License-Identifier: GPL-3.0-or-later
"""NotificationVolume: the address table on every OS, the file the Python half writes, and the C that reads
it and scales a sound's volume."""

import os
import pathlib
import sys
import tempfile

os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
import check_native  # noqa: E402
from native_c import NATIVE, function, run  # noqa: E402

from parity_common import P  # noqa: E402

p = check_native.native_plugins()["notification_volume"]
assert p["name"] == "NotificationVolume" and set(p["os"]) == {"linux", "windows", "mac"}
for osname, tables in p["os"].items():
    t = tables["2.0.101989"]
    assert set(t["fn"]) == {"NV_PLAY"} and set(t["start"]) == {"NV_PLAY"}
    assert t["fn"]["NV_PLAY"][1] > 0x40, f"{osname}: the player is checked whole (its arguments)"

nv = P["NotificationVolume"]
assert nv.NATIVE is True and nv.RESTART_NEEDED is False and nv.DESCRIPTION
FILE = pathlib.Path(os.environ["XDG_CONFIG_HOME"]) / "oncord" / "native-notification-volume.txt"
assert FILE.read_text(encoding="utf-8") == "@volume\t100\n", FILE.read_text(encoding="utf-8")  # written at import
for typed, want in (("40", 40), ("12.6", 13), ("-3", 0), ("150", 100), ("0", 0)):
    nv.SETTINGS.set("notificationVolume", typed)
    assert FILE.read_text(encoding="utf-8") == f"@volume\t{want}\n", (typed, FILE.read_text(encoding="utf-8"))
assert nv.percent(float("nan")) == 100 and nv.percent("x") == 100

# plugins are imported before the settings are wired up: the file gets the saved value after that
import time

import oncord_api  # noqa: E402

real = oncord_api.hooks["settings"]
oncord_api.hooks["save_config"]("NotificationVolume", {"notificationVolume": 35})
oncord_api.hooks["settings"] = dict
nv.FILE.write_when_ready(nv._write)
assert FILE.read_text(encoding="utf-8") == "@volume\t100\n"
oncord_api.hooks["settings"] = real
for _ in range(100):
    if FILE.read_text(encoding="utf-8") == "@volume\t35\n":
        break
    time.sleep(0.02)
assert FILE.read_text(encoding="utf-8") == "@volume\t35\n"

src = (NATIVE.parent.parent / "plugins" / "notification_volume" / "native.c").read_text(encoding="utf-8")
assert 'native_on("NotificationVolume")' in src
HARNESS = r"""
#include <stdio.h>
#include <stdint.h>
#include <string.h>
static int on = 1, pct = 100;
#define native_on(n) on
static int nv_current(void) { return pct; }
typedef void (*nv_play_fn)(void *a, void *b, void *c, float volume, uintptr_t play, void *d, void *e, uintptr_t f);
static void fake(void *a, void *b, void *c, float v, uintptr_t play, void *d, void *e, uintptr_t f) {
    printf("%%p %%p %%p %%.4f %%lu %%p %%p %%lu\n", a, b, c, v, (unsigned long)play, d, e, (unsigned long)f);
}
static nv_play_fn nv_orig = fake;
%(parse)s
%(scale)s
%(hook)s
int main(int argc, char **argv) {
    if (argv[1][0] == 'p') {                 // parse each line of stdin's text as a whole file
        char buf[512]; size_t n = fread(buf, 1, sizeof buf - 1, stdin); buf[n] = 0;
        printf("%%d\n", nv_parse(buf));
        return 0;
    }
    sscanf(argv[1], "%%d", &pct); on = argv[2][0] == '1';
    float v; sscanf(argv[3], "%%f", &v);
    nv_hook((void *)0x11, (void *)0x22, (void *)0x33, v, 1, (void *)0x44, (void *)0x55, 0x66);
    return 0;
}
"""
code = HARNESS % {
    "parse": function(src, "nv_parse"),
    "scale": function(src, "nv_scale"),
    "hook": function(src, "nv_hook"),
}
if run(code, "p", stdin="") is None:
    print("NotificationVolume: table and file ok; no C compiler, C half skipped")
    sys.exit(0)


def parse(text):
    return int(run(code, "p", stdin=text))


assert parse("@volume\t40\n") == 40 and parse("@volume\t0\n") == 0 and parse("@volume\t100\n") == 100
assert parse("@other\t1\n@volume\t7\n") == 7 and parse("@volume\t250\n") == 100
assert parse("") == -1 and parse("@volume\t-5\n") == -1 and parse("volume\t5\n") == -1


def hook(pct, on, v):
    return run(code, pct, on, v).split()


out = hook(40, 1, 0.8)
assert out[3] == "0.3200" and out[4] == "1" and out[7] == "102", out  # only the volume changes
assert [int(x, 16) for x in out[:3] + out[5:7]] == [0x11, 0x22, 0x33, 0x44, 0x55]
assert hook(40, 0, 0.8)[3] == "0.8000"  # off: as Discord plays it
assert hook(100, 1, 0.8)[3] == "0.8000" and hook(0, 1, 0.8)[3] == "0.0000"
assert hook(50, 1, 0.0)[3] == "0.0000"
print("NotificationVolume native ok")
