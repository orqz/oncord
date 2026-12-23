# SPDX-License-Identifier: GPL-3.0-or-later
"""TypingTweaks: the address table, and native.c compiled with stand-ins for Phoenix's typing_line (the
chat) and typing_text (the list of channels). Three or fewer names, or the plugin off, pass Phoenix's own
list."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native
from native_c import NATIVE, function, run

p = check_native.native_plugins()["typing_tweaks"]
assert p["name"] == "TypingTweaks" and set(p["os"]) == {"linux", "windows", "mac"}, p["os"].keys()
for osname, tables in p["os"].items():
    t = tables["2.0.101989"]
    assert set(t["fn"]) == {"TT_LINE", "TT_TEXT"} == set(t["start"]), osname
    assert all(row[1] > 0x100 for row in t["fn"].values()), f"{osname}: checked whole"

src = (NATIVE.parent.parent / "plugins" / "typing_tweaks" / "native.c").read_text(encoding="utf-8")
py = (ROOT / "plugins" / "typing_tweaks" / "plugin.py").read_text(encoding="utf-8")
assert "_oncord_tt_stub" in src and "TT_DETOUR" in src
assert "_oncord_tt_line_stub" in src and "TT_LINE_DETOUR" in src
assert "RESTART_NEEDED = False" in py and "NATIVE = True" in py and "native_on(TT_NAME)" in src

code = (
    r"""
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#define TT_NAME "TypingTweaks"
static int on = 1;
static int native_on(const char *n) { (void)n; return on; }
struct tt_string { size_t cap; const char *ptr; size_t len; };
typedef void *(*tt_text_fn)(void *out, const struct tt_string *names, size_t count, void *intl, const void *vtable);
static char got[256]; static size_t got_n; static const void *got_list; static void *got_intl; static const void *got_vt;
static void *fake_text(void *out, const struct tt_string *names, size_t count, void *intl, const void *vt) {
    got[0] = 0; got_n = count; got_list = names; got_intl = intl; got_vt = vt;
    for (size_t i = 0; i < count && i < 3; i++) { strncat(got, names[i].ptr, names[i].len); strcat(got, "|"); }
    return out;
}
static tt_text_fn tt_orig = fake_text;
#define CALL_OUT(f, out, ...) (f)((out), __VA_ARGS__)
"""
    + src[src.index("struct tt_arc {") : src.index("typedef void *(*tt_line_fn)")]
    + r"""
typedef void *(*tt_line_fn)(void *out, const struct tt_line *line, void *a, void *b);
static struct tt_line seen;
static void *fake_line(void *out, const struct tt_line *line, void *a, void *b) {
    seen = *line; got[0] = 0; got_n = line->count; got_list = line->names; got_intl = a; got_vt = b;
    for (size_t i = 0; i < line->count && i < 3; i++) {
        strncat(got, line->names[i].arc->text, line->names[i].len);
        strcat(got, "|");
    }
    return out;
}
static tt_line_fn tt_orig_line = fake_line;
"""
    + "\n".join(function(src, name) for name in ("tt_others", "tt_line", "tt_text"))
    + r"""
static void line(size_t count, size_t passed, const char *text, int same) {
    struct tt_arc a = {2, 1, "Ana"}, b = {2, 1, "Ben"}, c = {2, 1, "Cy"};
    struct tt_name names[6] = {{&a, 3}, {&b, 3}, {&c, 2}, {&a, 3}, {&b, 3}, {&c, 2}};
    struct tt_line l = {6, names, count, {0}};
    for (size_t i = 0; i < sizeof l.rest; i++) l.rest[i] = (uint8_t)(i + 1);
    struct tt_line before = l;
    if (tt_line((void *)1, &l, (void *)2, (void *)3) != (void *)1 || got_n != passed || strcmp(got, text)
        || got_intl != (void *)2 || got_vt != (void *)3 || (got_list == names) != same
        || memcmp(seen.rest, before.rest, sizeof before.rest) || memcmp(&l, &before, sizeof l)
        || a.strong != 2 || b.strong != 2 || c.strong != 2) {
        printf("line %zu got %zu '%s'\n", count, got_n, got); exit(1);
    }
}
static void want(const struct tt_string *list, size_t n, size_t count, const char *text, int same) {
    if (tt_text((void *)1, list, n, (void *)2, (void *)3) != (void *)1 || got_n != count || strcmp(got, text)
        || got_intl != (void *)2 || got_vt != (void *)3 || (same && got_list != list)) {
        printf("n=%zu got %zu '%s'\n", n, got_n, got); exit(1);
    }
}
int main(void) {
    struct tt_string l[6] = {{3, "Ana", 3}, {3, "Ben", 3}, {3, "Cy", 2}, {3, "Dee", 3}, {3, "Eve", 3}, {0, "Fa", 2}};
    want(l, 1, 1, "Ana|", 1);
    want(l, 3, 3, "Ana|Ben|Cy|", 1);
    want(l, 4, 3, "Ana|Ben|2 others|", 0);
    want(l, 6, 3, "Ana|Ben|4 others|", 0);
    want(l, 0, 0, "", 1);
    line(0, 0, "", 1);
    line(1, 1, "Ana|", 1);
    line(3, 3, "Ana|Ben|Cy|", 1);
    line(4, 3, "Ana|Ben|2 others|", 0);
    line(6, 3, "Ana|Ben|4 others|", 0);
    on = 0; want(l, 6, 6, "Ana|Ben|Cy|", 1);
    line(6, 6, "Ana|Ben|Cy|", 1);
    puts("ok");
    return 0;
}
"""
)
out = run(code)
if out is None:
    print("TypingTweaks: table ok; no C compiler, C half skipped")
    sys.exit(0)
assert out.strip() == "ok", out
print("TypingTweaks ok")
