# SPDX-License-Identifier: GPL-3.0-or-later
"""NoServerEmojis: nse_filter from native.c, compiled and run on fake matches. Skipped without a C
compiler."""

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
struct = re.search(r"^struct nse_iter \{[^}]*\};", src, re.M).group(0)
HARNESS = r"""
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define NSE_STRIDE %(stride)s
%(struct)s
%(filter)s
static uint8_t buf[8 * NSE_STRIDE];
static void fill(const char *kinds) {   /* u: Unicode, s: server; tag = index */
    memset(buf, 0, sizeof buf);
    for (size_t i = 0; kinds[i]; i++) {
        uint8_t *m = buf + i * NSE_STRIDE;
        *(uint64_t *)m = kinds[i] == 's';
        m[NSE_STRIDE - 1] = (uint8_t)('a' + i);
    }
}
static void run(const char *kinds) {
    fill(kinds);
    size_t n = strlen(kinds);
    struct nse_iter it = {buf, buf, 8, buf + n * NSE_STRIDE};
    size_t gone = nse_filter(&it);
    printf("%%s: gone %%zu kept ", kinds, gone);
    for (uint8_t *m = it.ptr; m < it.end; m += NSE_STRIDE) putchar(m[NSE_STRIDE - 1]);
    printf(" past ");
    for (uint8_t *m = it.end; m < buf + n * NSE_STRIDE; m += NSE_STRIDE) putchar(m[NSE_STRIDE - 1]);
    printf("\n");
}
int main(void) {
    run("usuus"); run("ssss"); run("uuu"); run("");
    struct nse_iter bad = {buf, buf, 8, buf + 5};   /* not whole matches: left alone */
    printf("bad: gone %%zu end %%d\n", nse_filter(&bad), (int)(bad.end - buf));
    printf("null: gone %%zu\n", nse_filter(NULL));
    return 0;
}
"""
EXPECTED = """usuus: gone 2 kept acd past be
ssss: gone 4 kept  past abcd
uuu: gone 0 kept abc past 
: gone 0 kept  past 
bad: gone 0 end 5
null: gone 0
"""
cc = next((c for c in ("cc", "gcc", "clang") if shutil.which(c)), None)
if not cc:
    print("NoServerEmojis filter: no C compiler here, skipped")
    sys.exit(0)
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    c, exe = pathlib.Path(d) / "nse.c", pathlib.Path(d) / "nse"
    c.write_text(HARNESS % {"stride": stride, "struct": struct, "filter": function(src, "nse_filter")})
    r = subprocess.run([cc, "-std=gnu11", "-Wall", "-Werror", "-o", str(exe), str(c)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    got = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
assert got == EXPECTED, "\n" + got
print("NoServerEmojis filter ok")
