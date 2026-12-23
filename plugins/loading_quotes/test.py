# SPDX-License-Identifier: GPL-3.0-or-later
"""LoadingQuotes: the address table on every OS, our own lines (none from Vencord's list), and the C that
splits lines, picks one and reads the settings."""

import os
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native
from native_c import NATIVE, defines, function, run

p = check_native.native_plugins()["loading_quotes"]
assert p["name"] == "LoadingQuotes" and set(p["os"]) == {"linux", "windows", "mac"}
for osname, tables in p["os"].items():
    t = tables["2.0.101989"]
    assert set(t["fn"]) == {"LQ_TIP"} == set(t["start"]) and not t["data"] and not t["patch"], osname

src = (NATIVE.parent.parent / "plugins" / "loading_quotes" / "native.c").read_text(encoding="utf-8")
py = (ROOT / "plugins" / "loading_quotes" / "plugin.py").read_text(encoding="utf-8")
assert "RESTART_NEEDED = False" in py
for key in ("enablePhoenixTips", "additionalQuotes", "additionalQuotesDelimiter"):
    assert f'"{key}"' in py and f'"{key}"' in src, key
assert "native_on(LQ_NAME)" in src and "fits(B, TRANSLATE)" in src
ours = re.findall(r'^    "(.*)",$', src.split("LQ_OURS[] = {")[1].split("};")[0], re.M)
assert len(ours) >= 15 and all("$[" not in q for q in ours)  # "$[" would be read as a key mark
work = pathlib.Path(os.environ.get("ONCORD_PHX_DIR", pathlib.Path.home() / "Downloads/oncord-work-unzip/oncord-work"))
vq = work / "src/vencord/src/plugins/loadingQuotes/quotes.txt"
if vq.exists():  # no line of ours shares four words in a row with Vencord's
    theirs = vq.read_text(errors="ignore").lower()
    for q in ours:
        w = q.lower().split()
        assert q.lower() not in theirs and not any(" ".join(w[i : i + 4]) in theirs for i in range(len(w) - 3)), q

# the tip builder bounds its index at 0x39
bins = {
    "linux": work / "dl-phx-linux/discord-phoenix",
    "windows": work / "dl-phx-win/Discord.exe",
    "mac": work / "dl-phx-mac/Discord",
}
checked = []
for osname, path in bins.items():
    if not path.exists():
        continue
    fh = open(path, "rb")
    m = check_native.mmap.mmap(fh.fileno(), 0, access=check_native.mmap.ACCESS_READ)
    loads = {"linux": check_native.elf_loads, "windows": check_native.pe_loads, "mac": check_native.macho_loads}[
        osname
    ](m)

    def read(va, n, loads=loads, m=m):
        for v, o, sz in loads:
            if v <= va and va + n <= v + sz:
                return m[o + va - v : o + va - v + n]
        return b""

    a = p["os"][osname]["2.0.101989"]["fn"]["LQ_TIP"][0]
    head = read(a, 0x40)
    if osname == "mac":
        assert bytes.fromhex("1fe400f1") in head, osname  # cmp x0, #0x39
    else:
        assert b"\x48\x83\xfe\x39" in head or b"\x48\x83\xfa\x39" in head, osname  # cmp rsi/rdx, 0x39
    checked.append(osname)

HARNESS = r"""
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#define LQ_NAME "LoadingQuotes"
%(defs)s
%(fns)s
int main(int argc, char **argv) {
    const char *what = argv[1];
    if (!strcmp(what, "split")) {
        char *t = strdup(argv[2]); const char *parts[8];
        size_t n = lq_split(t, argv[3], parts, 8);
        for (size_t i = 0; i < n; i++) printf("[%%s]", parts[i]);
        printf("\n");
        return 0;
    }
    if (!strcmp(what, "pick")) {
        printf("%%d\n", lq_pick(strtoull(argv[2], NULL, 10), atoi(argv[3]), atoi(argv[4]), atoi(argv[5])));
        return 0;
    }
    (void)argc;
    return 1;
}
"""
code = HARNESS % {
    "defs": defines(src, "LQ_PHOENIX_TIPS"),
    "fns": "\n".join(function(src, f) for f in ("lq_split", "lq_pick")),
}
if run(code, "pick", "0", "1", "0", "0") is None:
    print("LoadingQuotes: table ok; no C compiler, C half skipped")
    sys.exit(0)


def r(*a):
    return run(code, *a).strip()


assert r("split", "one | two|| three ", "|") == "[one][two][three]"
assert r("split", "a;;b;;", ";;") == "[a][b]"
assert r("split", "", "|") == ""
assert r("split", "only", "") == "[only]"
# ours (20) then yours (3), then Phoenix's 58 when kept
assert r("pick", 5, 20, 3, 0) == "5" and r("pick", 22, 20, 3, 0) == "22" and r("pick", 23, 20, 3, 0) == "0"
assert r("pick", 23, 20, 3, 1) == "-1" and r("pick", 80, 20, 3, 1) == "-1" and r("pick", 81, 20, 3, 1) == "0"
assert r("pick", 7, 0, 0, 0) == "-1"  # nothing to show: Phoenix's own
print("LoadingQuotes native ok" + (f" (tip builders: {', '.join(checked)})" if checked else ""))
