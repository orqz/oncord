# SPDX-License-Identifier: GPL-3.0-or-later
"""InAppNotices' native half: a banner has the theme's colours, whichever way the theme refers to them
(preload/core/theme.h), and the fixed dark ones without a theme."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
from native_c import NATIVE, THEME, function, run  # noqa: E402

src = (ROOT / "plugins" / "in_app_notices" / "native.c").read_text(encoding="utf-8")
start = src.index("enum {\n    IAN_BG,")

CODE = (
    "#include <assert.h>\n#include <stdint.h>\n#include <string.h>\n"
    + THEME
    + src[start : src.index("static void ian_find_tokens")]
    + function(src, "ian_rgba")
    + "\n"
    + (NATIVE / "text_colour.h").read_text(encoding="utf-8")
    + r"""
#define CALL_OUT(f, out, ...) (f)((out), __VA_ARGS__)
#define NATIVE_AT(b, i) fns[i]
enum { IAN_TEXT_NEW, IAN_TEXT_INTO_ANY };
static void *fns[2];
static struct { uintptr_t div_location; } page_build, *B = &page_build;
static uintptr_t base;
typedef uint8_t ian_buf[0x400] __attribute__((aligned(16)));
typedef void *(*ian_into_any_fn)(void *out, void *from);
typedef void *(*ian_text_new_fn)(void *out, uint32_t style, void *text, const void *location);
static uint32_t drawn[2];
static void *fake_new(void *out, uint32_t style, void *text, const void *loc) {
    (void)style, (void)text, (void)loc;
    return out;
}
static void *fake_any(void *out, void *text) {
    memcpy(drawn, (char *)text + 0x2d8, sizeof drawn);
    return out;
}
static void ian_push(uint8_t *div, void *any) { (void)div, (void)any; }
"""
    + function(src, "ian_push_text")
    + r"""
int main(void) {
    fns[IAN_TEXT_NEW] = fake_new;
    fns[IAN_TEXT_INTO_ANY] = fake_any;
    ian_push_text(NULL, "hi", 3, 0x11223344);
    assert(drawn[0] == 10 && drawn[1] == 0x11223344);
    static uint64_t theme[26];
    static uint32_t data[64], out[IAN_NCOLOURS];
    static const int in[] = {0, 0x70 / 4, 0x10 / 4};
    for (int k = 0; k < IAN_NCOLOURS; k++) assert(ian_token_names[k]), ian_tokens[k] = 7 * k;
    ian_tokens[IAN_ACCENT] = -1;   // a name this Phoenix doesn't have
    for (uint64_t tag = 0; tag < 4; tag++) {
        memset(data, 0, sizeof data);
        for (int k = 0; tag < 3 && k < IAN_ACCENT; k++) data[in[tag] + 7 * k] = 0x1000u + k;
        theme[2] = tag;
        theme[3] = (uintptr_t)data;
        ian_rgba((uint8_t *)theme, out);
        for (int k = 0; k < IAN_NCOLOURS; k++)
            assert(out[k] == (tag < 3 && k != IAN_ACCENT ? 0x1000u + k : ian_fallback[k]));
    }
    ian_rgba(NULL, out);
    assert(!memcmp(out, ian_fallback, sizeof out));
    puts("InAppNotices native ok");
    return 0;
}
"""
)
out = run(CODE)
print("InAppNotices native: no compiler, skipped" if out is None else out.strip())
