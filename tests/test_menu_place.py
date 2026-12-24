# SPDX-License-Identifier: GPL-3.0-or-later
"""The "oncord" row goes below a menu's first group (me_raise in preload/native/menu_entries.h),
every row of Phoenix's stays as it was, and me_has finds one by its id. Needs a C compiler."""

import re
from pathlib import Path

from native_c import function, run

ROOT = Path(__file__).resolve().parent.parent
src = (ROOT / "preload" / "native" / "menu_entries.h").read_text(encoding="utf-8")
src = src.replace("__attribute__((unused)) ", "")
sizes = "\n".join(re.findall(r"^#define ME_(?:TAG_SEPARATOR|TAG_ACTION|ROW_MAX|ITEM|ID_AT) .*", src, re.M))

CODE = (
    "#include <stdint.h>\n#include <stdlib.h>\n#include <string.h>\n#include <assert.h>\n"
    + sizes
    + "\nstruct me_vec { size_t cap; uint8_t *ptr; size_t len; };\n"
    + function(src, "me_push")
    + "\n"
    + "\n".join(function(src, f) for f in ("me_has", "me_line_at", "me_move", "me_raise", "me_raise_search"))
    + r"""
#define SERVER_ROW 0x4b0
static size_t row_size;
static void grow(void *vec) {
    struct me_vec *v = vec;
    v->cap = v->cap * 2 + 1;
    v->ptr = realloc(v->ptr, v->cap * row_size);
}
static void put(struct me_vec *v, char c) {   // '|' a line, anything else a row
    uint8_t row[ME_ROW_MAX];
    memset(row, c, sizeof row);
    *(uint64_t *)row = c == '|' ? ME_TAG_SEPARATOR : 2;
    me_push(v, row, row_size, grow);
}
static void check_by(void (*raise)(struct me_vec *, size_t, size_t), const char *menu, const char *want) {
    struct me_vec v = {0, NULL, 0};
    for (const char *c = menu; *c; c++) put(&v, *c);
    size_t before = v.len;
    put(&v, '|');
    put(&v, 'O');
    raise(&v, before, row_size);
    assert(v.len == strlen(want));
    for (size_t i = 0; i < v.len; i++) {
        const uint8_t *row = v.ptr + i * row_size;
        assert(*(const uint64_t *)row == (want[i] == '|' ? ME_TAG_SEPARATOR : 2));
        for (size_t k = 8; k < row_size; k++) assert(row[k] == (uint8_t)want[i]);
    }
    free(v.ptr);
}
static void check(const char *menu, const char *want) { check_by(me_raise, menu, want); }
int main(void) {
    for (int i = 0; i < 2; i++) {
        row_size = i ? SERVER_ROW : ME_ITEM;
        assert(row_size <= ME_ROW_MAX);
        check("ab|cd|e", "ab|O|cd|e");
        check("a|b", "a|O|b");
        check("abc", "abc|O");       // one group: at the end
        check("|a|b", "|a|O|b");     // a line on top isn't a group's end
        check("ab|", "ab|O|");
        check_by(me_raise_search, "c|g|ab", "c|g|O|ab");   // below "Search with Google"
        check_by(me_raise_search, "c|gh|ab", "c|gh|ab|O"); // not the menu it knows: at the end
    }
    struct me_vec v = {0, NULL, 0};   // only one of the two rows fitted
    put(&v, 'a'), put(&v, '|'), put(&v, 'b'), put(&v, '|');
    me_raise(&v, 3, row_size);
    assert(v.len == 4 && v.ptr[2 * row_size + 8] == 'b');
    free(v.ptr);

    v = (struct me_vec){0, NULL, 0};   // one row goes right below another one
    row_size = ME_ITEM;
    for (const char *c = "abcdO"; *c; c++) put(&v, *c);
    me_move(&v, 4, 2, ME_ITEM);
    for (int i = 0; i < 5; i++) assert(v.ptr[i * ME_ITEM + 8] == (uint8_t)"abOcd"[i]);
    me_move(&v, 4, 5, ME_ITEM);   // below the last one it stays where it is
    assert(v.len == 5 && v.ptr[4 * ME_ITEM + 8] == 'd');
    free(v.ptr);

    static uint8_t rows[2 * ME_ITEM] __attribute__((aligned(8)));   // a menu that has a row of Phoenix's
    v = (struct me_vec){2, rows, 2};
    *(uint64_t *)rows = ME_TAG_SEPARATOR;
    *(uint64_t *)(rows + ME_ITEM) = ME_TAG_ACTION;
    memcpy(rows + ME_ITEM + ME_ID_AT, "\x14record-voice-message", 21);
    assert(me_has(&v, "record-voice-message") && !me_has(&v, "record-voice") && !me_has(&v, "channel-attach"));
    assert(me_has(&v, "record-voice-message") == 2);   // the place below it
    v.len = 1;
    assert(!me_has(&v, "record-voice-message"));
    return 0;
}
"""
)
for name in ("cm_add_server_rows",):
    code = function((ROOT / "plugins" / "context_menu_api" / "native.c").read_text(encoding="utf-8"), name)
    assert code.index("before = v->len") < code.index("me_push(") < code.index("me_raise(v, before, CM_SITEM)")
assert "me_raise(v, before, ME_ITEM)" in function(src, "me_add_menu_items")
run(CODE)
print("menu place ok")
