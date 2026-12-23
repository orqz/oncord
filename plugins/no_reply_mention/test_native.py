# SPDX-License-Identifier: GPL-3.0-or-later
"""NoReplyMention's native.c: how a reply starts, for every mix of settings, Shift and list."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from native_c import function, run  # noqa: E402

SRC = (pathlib.Path(__file__).resolve().parent / "native.c").read_text(encoding="utf-8")
HARNESS = r"""
#include <stdint.h>
#include <string.h>
#define LOG(...) do {} while (0)
#define NRM_NAME "NoReplyMention"
typedef void (*nrm_start_fn)(void *pane, uint64_t message, uint32_t ping, uint32_t offer);
struct cr_table;
static struct cr_table *nrm_table;
static int on, listed;
static const char *who;
static int shift_pings;
static int native_on(const char *n) { (void)n; return on; }
static const char *native_setting(const char *p, const char *k, const char *t) { (void)p; (void)k; (void)t; return who; }
static int native_setting_on(const char *p, const char *k, int d) { (void)p; (void)k; (void)d; return shift_pings; }
static const char *cr_get(struct cr_table *t, uint64_t m) { (void)t; return listed && m == 77 ? "1" : NULL; }
static void started(void *pane, uint64_t message, uint32_t ping, uint32_t offer) {
    printf("%d %d %d %d\n", pane == (void *)5, message == 77, (int)ping, (int)offer);
}
static nrm_start_fn nrm_orig_start = started;
PLUGIN
int main(int argc, char **argv) {
    (void)argc;
    on = atoi(argv[1]); who = argv[2][0] == '-' ? NULL : argv[2]; shift_pings = atoi(argv[3]); listed = atoi(argv[4]);
    /* the upper bits of a bool's register mean nothing */
    nrm_start((void *)5, 77, 0xab00u | (uint32_t)atoi(argv[5]), 0xcd00u | (uint32_t)atoi(argv[6]));
    return 0;
}
"""


def test_how_a_reply_starts():
    code = HARNESS.replace("PLUGIN", function(SRC, "nrm_ping") + "\n" + function(SRC, "nrm_start"))

    def ping(ping=1, offer=1, on=1, who="True", shift_pings=0, listed=0):
        out = run(code, on, who, shift_pings, listed, ping, offer)
        if out is None:
            print("no C compiler, skipped")
            sys.exit(0)
        same_pane, same_message, got, offered = map(int, out.split())
        assert same_pane and same_message and offered == offer, "the rest is passed on as it was"
        return got

    assert ping() == 0, "the default: the ping starts off"
    assert ping(who="-") == 0, "the setting isn't written yet"
    assert ping(listed=1) == 1 and ping(listed=1, who="False") == 0 and ping(who="False") == 1
    # Shift (Phoenix has the ping off, with the switch offered)
    assert ping(ping=0) == 0 and ping(ping=0, listed=1) == 0
    assert ping(ping=0, shift_pings=1) == 1 and ping(ping=0, shift_pings=1, listed=1) == 0
    # your own message, or Shift in a DM: never a ping Phoenix didn't want
    assert ping(ping=0, offer=0, shift_pings=1) == 0
    # a DM
    assert ping(offer=0) == 0 and ping(offer=0, listed=1) == 1
    # off: as Phoenix has it
    assert ping(on=0) == 1 and ping(on=0, ping=0) == 0
    print("NoReplyMention native ok")


if __name__ == "__main__":
    test_how_a_reply_starts()
