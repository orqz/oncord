# SPDX-License-Identifier: GPL-3.0-or-later
"""NoF1: takes F1 and nothing else, only while it's on."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
from native_c import function, run  # noqa: E402

src = (ROOT / "plugins" / "no_f1" / "native.c").read_text(encoding="utf-8")
code = (
    r"""
#include <stdint.h>
#include <stdio.h>
#include <string.h>
enum { CP_TAKE = 1, CP_TAG_KEY_DOWN = 7, CP_KEY_PTR = 0x10, CP_KEY_LEN = 0x18, CP_KEY_CTRL = 0x38, CP_KEY_ALT, CP_KEY_SHIFT, CP_KEY_PLATFORM };
static int on = 1;
static int native_on(const char *name) { return on && !strcmp(name, "NoF1"); }
"""
    + function(src, "nf1_event")
    + r"""
static int press(uint32_t tag, const char *key, int modifier) {
    static uint64_t room[16];
    uint8_t *e = (uint8_t *)room;
    size_t len = strlen(key);
    memset(room, 0, sizeof room);
    memcpy(e, &tag, 4);
    memcpy(e + CP_KEY_PTR, &key, 8);
    memcpy(e + CP_KEY_LEN, &len, 8);
    if (modifier) e[modifier] = 1;
    return nf1_event(NULL, e, NULL);
}
int main(void) {
    printf("%d%d", press(7, "f1", 0), press(7, "f1", CP_KEY_SHIFT));
    printf(" %d%d%d%d", press(7, "f2", 0), press(7, "f10", 0), press(7, "f1", CP_KEY_CTRL), press(8, "f1", 0));
    on = 0;
    printf(" %d\n", press(7, "f1", 0));
    return 0;
}
"""
)
got = run(code)
assert got.strip() == "11 0000 0", got
print("NoF1 ok")
