# SPDX-License-Identifier: GPL-3.0-or-later
"""NoServerEmojis: nse_filter from native.c, compiled and run on fake matches."""

import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

NATIVE = pathlib.Path(__file__).resolve().parents[2] / "preload" / "native"
src = (NATIVE.parent.parent / "plugins" / "no_server_emojis" / "native.c").read_text(encoding="utf-8")
addr = (NATIVE.parent.parent / "plugins" / "no_server_emojis" / "native.addr.h").read_text(encoding="utf-8")


def function(text, name):
    m = re.search(r"^static [^\n;]*\b" + re.escape(name) + r"\(", text, re.M)
    assert m, name
    i = text.index("{", m.end())
    depth = 0
    for j in range(i, len(text)):
        depth += {"{": 1, "}": -1}.get(text[j], 0)
        if depth == 0:
            return text[m.start() : j + 1]
    raise AssertionError(name)


stride = re.search(r"#define NSE_STRIDE (0x[0-9a-f]+)", addr).group(1)
server = re.search(r"#define NSE_SERVER (0x[0-9a-f]+)", addr).group(1)
struct = re.search(r"^struct nse_iter \{[^}]*\};", src, re.M).group(0)
HARNESS = r"""
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define NSE_STRIDE %(stride)s
#define NSE_SERVER %(server)s
%(struct)s
%(filter)s
static uint8_t buf[8 * NSE_STRIDE];
static void fill(const char *kinds) {   /* u: Unicode, s: another server, h: this server; tag = index */
    memset(buf, 0, sizeof buf);
    for (size_t i = 0; kinds[i]; i++) {
        uint8_t *m = buf + i * NSE_STRIDE;
        *(uint64_t *)m = kinds[i] != 'u';
        const char *name = kinds[i] == 'h' ? "Home" : "Homes";
        memcpy(m + NSE_SERVER + 8, &name, 8);
        m[NSE_SERVER + 0x10] = kinds[i] == 'u' ? 0 : (uint8_t)strlen(name);
        m[NSE_STRIDE - 1] = (uint8_t)('a' + i);
    }
}
static void run(const char *kinds, const char *server) {
    fill(kinds);
    size_t n = strlen(kinds);
    struct nse_iter it = {buf, buf, 8, buf + n * NSE_STRIDE};
    size_t gone = nse_filter(&it, server);
    printf("%%s: gone %%zu kept ", kinds, gone);
    for (uint8_t *m = it.ptr; m < it.end; m += NSE_STRIDE) putchar(m[NSE_STRIDE - 1]);
    printf(" past ");
    for (uint8_t *m = it.end; m < buf + n * NSE_STRIDE; m += NSE_STRIDE) putchar(m[NSE_STRIDE - 1]);
    printf("\n");
}
int main(void) {
    run("usuus", NULL); run("ssss", NULL); run("uuu", NULL); run("", NULL);
    run("hsuh", NULL); run("hsuh", ""); run("hsuh", "Home");
    struct nse_iter bad = {buf, buf, 8, buf + 5};   /* not whole matches: left alone */
    printf("bad: gone %%zu end %%d\n", nse_filter(&bad, NULL), (int)(bad.end - buf));
    printf("null: gone %%zu\n", nse_filter(NULL, NULL));
    return 0;
}
"""
EXPECTED = """usuus: gone 2 kept acd past be
ssss: gone 4 kept  past abcd
uuu: gone 0 kept abc past 
: gone 0 kept  past 
hsuh: gone 3 kept c past bad
hsuh: gone 3 kept c past bad
hsuh: gone 1 kept acd past b
bad: gone 0 end 5
null: gone 0
"""

sys.path.insert(0, str(NATIVE.parent.parent / "tests"))
from parity_common import P, dispatch, send, set_setting, turn_on

plugin = P["NoServerEmojis"]
turn_on("NoServerEmojis")
dispatch("GUILD_CREATE", {"id": "5", "name": "Home", "channels": [{"id": "51", "type": 0, "name": "a"}], "roles": []})
send("GET", "/api/v9/channels/51/messages?limit=50")
assert not plugin.FILE.options, "not needed for only standard emojis"
set_setting("NoServerEmojis", "shownEmojis", "currentServer")
assert plugin.FILE.options == {"server": "Home"} and "@server\tHome\n" in plugin.FILE.path.read_text(encoding="utf-8")
send("POST", "/api/v9/channels/77/typing")
assert plugin.FILE.options == {"server": ""}

cc = next((c for c in ("cc", "gcc", "clang") if shutil.which(c)), None)
if not cc:
    print("NoServerEmojis filter: no C compiler here, skipped")
    sys.exit(0)
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    c, exe = pathlib.Path(d) / "nse.c", pathlib.Path(d) / "nse"
    c.write_text(
        HARNESS
        % {
            "stride": stride,
            "server": server,
            "struct": struct,
            "filter": function(src, "nse_is_from") + function(src, "nse_filter"),
        }
    )
    r = subprocess.run([cc, "-std=gnu11", "-Wall", "-Werror", "-o", str(exe), str(c)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    got = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
assert got == EXPECTED, "\n" + got
print("NoServerEmojis filter ok")
