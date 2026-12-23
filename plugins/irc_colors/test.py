# SPDX-License-Identifier: GPL-3.0-or-later
"""IrcColors: native.c works out the same colour for the member list as plugin.py does for chat."""

import colorsys
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tests"))
from native_c import function, run

from parity_common import P, set_setting

C = (HERE / "native.c").read_text(encoding="utf-8")
CODE = (
    r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static int on = 1, listed = 1, dms, uncoloured;
static const char *seed;
static int native_on(const char *name) { return on; }
static int native_setting_on(const char *plugin, const char *key, int def) {
    return !strcmp(key, "memberListColors") ? listed : !strcmp(key, "applyColorOnlyInDms") ? dms : uncoloured;
}
static const char *native_setting(const char *plugin, const char *key, const char *type) { return seed; }
static int native_setting_int(const char *plugin, const char *key, int def, int lo, int hi) { return def; }
"""
    + "".join(line + "\n" for line in C.splitlines() if line.startswith(("#define XX", "#define IRC ")))
    + "\n".join(function(C, f) for f in ("xx_turn", "xx_round", "xx_hash", "irc_listed", "irc_member"))
    + r"""
int main(int argc, char **argv) {
    float c[4];
    if (argc == 1) {
        #define SAYS(want, server, coloured) if (irc_member(server, 7, coloured, c) != (want)) return __LINE__
        SAYS(1, 5, 1);
        SAYS(1, 0, 0);
        uncoloured = 1; SAYS(0, 5, 1); SAYS(1, 5, 0);
        uncoloured = 0, dms = 1; SAYS(0, 5, 0); SAYS(1, 0, 0);
        dms = 0, listed = 0; SAYS(0, 5, 0);
        listed = 1, on = 0; SAYS(0, 5, 0);
        return 0;
    }
    seed = argv[2];
    if (!irc_member(5, strtoull(argv[1], NULL, 10), 0, c)) return 1;
    printf("%.6f %.6f %.6f %.6f", c[0], c[1], c[2], c[3]);
}
"""
)


def test_member_list_colours():
    irc = P["IrcColors"]
    assert irc.SETTINGS.store.memberListColors is True, "as in Vencord"
    if run(CODE) is None:
        return print("no C compiler: skipped")
    for user, seed in (
        ("7", ""),
        ("100000000000000002", ""),
        ("1", "abc"),
        ("100000000000000002", "a longer seed " * 5),
    ):
        set_setting("IrcColors", "seed", seed)
        h, s, light, a = map(float, run(CODE, user, seed).split())
        assert a == 1
        rgb = "".join(f"{round(v * 255):02x}" for v in colorsys.hls_to_rgb(h, light, s))
        assert rgb == irc.color(user), (user, seed)
    set_setting("IrcColors", "seed", "")
    print("IrcColors: chat and member list agree")


if __name__ == "__main__":
    test_member_list_colours()
