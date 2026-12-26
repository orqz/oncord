# SPDX-License-Identifier: GPL-3.0-or-later
"""StreamerModeOnStream: which streams count, and that the mode only goes off if the plugin switched it on."""

import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
from helpers import wait_for  # noqa: E402
from native_c import function, run  # noqa: E402

from parity_common import ME, P, dispatch, turn_on  # noqa: E402

N = "StreamerModeOnStream"
sm = P[N]
sm.FILE.path = pathlib.Path(tempfile.mkdtemp()) / "native-streamer-mode.txt"
sm.SIGNED_IN = 0.05
turn_on(N)


def said():
    return dict(line[1:].split("\t") for line in sm.FILE.path.read_text(encoding="utf-8").splitlines())


def stream(event, who, where="guild:1:2"):
    dispatch(f"STREAM_{event}", {"stream_key": f"{where}:{who}"})
    return said()["live"]


dispatch("READY", {"user": {"id": ME}})
assert wait_for(lambda: said()["live"] == "0")
assert stream("CREATE", "77") == "0"
assert stream("CREATE", ME) == "1" and stream("DELETE", "77") == "1" and stream("DELETE", ME) == "0"
assert stream("CREATE", ME, "call:5") == "1"
sm.on_command("ours 1")
assert said() == {"live": "1", "ours": "1"}
dispatch("READY", {"user": {"id": ME}})  # Discord was closed while you streamed
assert said()["live"] == "" and wait_for(lambda: said() == {"live": "0", "ours": "1"})
sm.on_switch(False)
sm.write()
assert said()["ours"] == "0"

src = (ROOT / "plugins" / "streamer_mode_on_stream" / "native.c").read_text(encoding="utf-8")
code = (
    r"""
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define SMS_NAME "x"
#define LOG(...) ((void)0)
struct cr_table;
static struct cr_table *sms_file;
static int sms_live = -1, on = 1, mode;
static void *sms_app = &mode;
static const char *live = "", *ours = "0";
static int native_on(const char *n) { (void)n; return on; }
static void cr_reload(struct cr_table *t) { (void)t; }
static const char *cr_opt(struct cr_table *t, const char *k) { (void)t; return *k == 'l' ? live : ours; }
static void set(uint32_t v, uint32_t by_itself, void *app) { (void)app; mode = (int)v; printf("set%u%u ", v, by_itself); }
static uint8_t get(void *app) { (void)app; return (uint8_t)mode; }
static void (*sms_set)(uint32_t, uint32_t, void *) = set;
static uint8_t (*sms_get)(void *) = get;
static void panel_request(const char *n, const char *c) { (void)n; ours = c + 5; }
"""
    + function(src, "sms_option")
    + function(src, "sms_tick")
    + r"""
static void say(const char *l) { live = l; sms_tick(); sms_tick(); printf("%d%s ", mode, ours); }
int main(void) {
    say(""), say("0"), say("1"), say("0"), printf("| ");
    mode = 1, say("1"), say("0"), printf("| ");               // on before: stays on
    mode = 0, say("1"), mode = 0, say("0"), printf("| ");     // switched off by hand meanwhile
    ours = "1", mode = 1, sms_live = -1, say(""), say("0"), printf("| ");   // left on by a crash
    on = 0, say("1"), printf("\n");
    return 0;
}
"""
)
got = run(code).strip()
assert got == "00 00 set10 11 set00 00 | 10 10 | set10 11 00 | 11 set00 00 | 00", got
print("StreamerModeOnStream ok")
