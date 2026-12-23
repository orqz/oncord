# SPDX-License-Identifier: GPL-3.0-or-later
"""NoMosaic: the address table on every OS, and nm_split compiled on its own with stand-ins for Phoenix's
functions.
Whether Phoenix's one-item path copes with several calls per row needs a logged-in live test.
"""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native
from native_c import NATIVE, defines, function, run

p = check_native.native_plugins()["no_mosaic"]
assert p["name"] == "NoMosaic" and set(p["os"]) == {"linux", "windows", "mac"}
for osname, tables in p["os"].items():
    t = tables["2.0.101989"]
    assert set(t["fn"]) == {"NM_MOSAIC", "NM_ROWS", "NM_CHILD"} and set(t["start"]) == {"NM_MOSAIC"}
    assert t["fn"]["NM_MOSAIC"][1] > 0x40 and t["fn"]["NM_ROWS"][1] > 0x40, (
        f"{osname}: mosaic and rows are checked whole"
    )

src = (NATIVE.parent.parent / "plugins" / "no_mosaic" / "native.c").read_text(encoding="utf-8")
py = (ROOT / "plugins" / "no_mosaic" / "plugin.py").read_text(encoding="utf-8")
assert "RESTART_NEEDED = False" in py and 'native_on("NoMosaic")' in src

HARNESS = r"""
#include <stdio.h>
#include <stdint.h>
#include <string.h>
%(defs)s
typedef void *(*nm_mosaic_fn)(void *self, uint8_t *model, void *cx);
typedef void *(*nm_child_fn)(void *column, void *element);
%(split)s
static uint8_t model[0x100];
static uintptr_t base_items;
static int calls, null_at = -1;
static char elems[64][64];
static void *fake_mosaic(void *self, uint8_t *m, void *cx) {
    uintptr_t items, count, others; memcpy(&items, m + NM_ITEMS, 8); memcpy(&count, m + NM_COUNT, 8); memcpy(&others, m + NM_OTHERS, 8);
    int k = calls++;
    snprintf(elems[k], 64, "[%%d:%%lu:o%%lu:q%%d]", (int)((items - base_items) / NM_ITEM), (unsigned long)count, (unsigned long)others, m[NM_NO_NOTICE]);
    if (k == null_at) return NULL;
    return elems[k];
}
static void *fake_child(void *col, void *e) { strcat((char *)col, "+"); strcat((char *)col, (char *)e); return col; }
int main(int argc, char **argv) {
    uintptr_t n = 0; sscanf(argv[1], "%%lu", &n); sscanf(argv[2], "%%d", &null_at);
    base_items = 0x10000;
    uintptr_t others = 2; memcpy(model + NM_ITEMS, &base_items, 8); memcpy(model + NM_COUNT, &n, 8); memcpy(model + NM_OTHERS, &others, 8);
    model[NM_NO_NOTICE] = 0;
    char *out = nm_split(fake_mosaic, fake_child, NULL, model, NULL);
    uintptr_t a, b, c; memcpy(&a, model + NM_ITEMS, 8); memcpy(&b, model + NM_COUNT, 8); memcpy(&c, model + NM_OTHERS, 8);
    printf("%%s %%d %%d\n", out ? out : "NULL", calls, a == base_items && b == n && c == 2 && model[NM_NO_NOTICE] == 0);
    return 0;
}
"""
code = HARNESS % {
    "defs": defines(src, "NM_ITEM", "NM_ITEMS", "NM_COUNT", "NM_OTHERS", "NM_NO_NOTICE", "NM_MOST"),
    "split": function(src, "nm_split"),
}
if run(code, 1, -1) is None:
    print("NoMosaic: table ok; no C compiler, C half skipped")
    sys.exit(0)
# three items: each alone, the others (2) and the notice (q0) only with the last, model put back
assert run(code, 3, -1).split() == ["[0:1:o0:q1]+[1:1:o0:q1]+[2:1:o2:q0]", "3", "1"], run(code, 3, -1)
# an item without an element is skipped; the next one heads the column
assert run(code, 3, 0).split() == ["[1:1:o0:q1]+[2:1:o2:q0]", "3", "1"]
# one item, or none, or more than a message can have: Phoenix's own call, untouched
assert run(code, 1, -1).split() == ["[0:1:o2:q0]", "1", "1"]
assert run(code, 0, -1).split() == ["[0:0:o2:q0]", "1", "1"]
assert run(code, 51, -1).split() == ["[0:51:o2:q0]", "1", "1"]
assert run(code, 10, -1).split()[1] == "10"
print("NoMosaic native ok")
