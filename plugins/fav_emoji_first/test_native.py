# SPDX-License-Identifier: GPL-3.0-or-later
"""FavoriteEmojiFirst's native half: the file it reads, the new order, and what is dropped. Phoenix's search is a
stand-in."""

import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native  # noqa: E402
from native_c import FILES, run  # noqa: E402

table = check_native.native_plugins()["fav_emoji_first"]
assert table["name"] == "FavoriteEmojiFirst" and set(table["os"]) == {"linux", "windows", "mac"}
src = (ROOT / "plugins" / "fav_emoji_first" / "native.c").read_text(encoding="utf-8")

CODE = (
    r"""
#include <stdint.h>
#include <string.h>
#include <assert.h>
"""
    + FILES
    + r"""
#define NATIVE_MAC 0
enum { FEF_SEARCH, FEF_DROP, FEF_NFN };
struct native_build { int none; };
static int is_on = 1;
static int native_on(const char *name) { return is_on && !strcmp(name, "FavoriteEmojiFirst"); }
static void drop(void *rows, size_t n);
#define NATIVE_AT(b, i) ((void)(b), (void *)drop)
"""
    + src[src.index("#define FEF_NAME") : src.index("static void fef_install")]
    + r"""
static const struct { uint64_t id; const char *name; } FOUND[] = {
    {0, "head_bandage"}, {1, "headphones"}, {0, "headphones"}, {555000000000000001, "heart"}, {0, "heart"},
    {555000000000000002, "hedge"}, {0, "100"},
};
#define N (sizeof FOUND / sizeof *FOUND)
static size_t asked, dropped;
static char gone[64];
static void drop(void *rows, size_t n) {
    dropped = n;
    for (size_t i = 0; i < n; i++) {
        const struct fef_row *r = (void *)((uint8_t *)rows + i * FEF_ROW);
        snprintf(gone + strlen(gone), sizeof gone - strlen(gone), "%zu ", (size_t)((const uint8_t *)r)[0x120]);
    }
}
static struct fef_vec *search(struct fef_vec *out, void *state, void *place, const char *text, size_t text_len,
    size_t limit, void *emoticon, uint8_t flag) {
    assert(state == (void *)1 && place == (void *)2 && !strcmp(text, "hea") && text_len == 3 && emoticon == (void *)3 && flag == 1);
    asked = limit;
    size_t n = limit && limit < N ? limit : N;
    *out = (struct fef_vec){N, calloc(N, FEF_ROW), n};
    for (size_t i = 0; i < n; i++) {
        struct fef_row *r = (void *)(out->ptr + i * FEF_ROW);
        *r = (struct fef_row){FOUND[i].id != 0, FOUND[i].id, 0, FOUND[i].name, strlen(FOUND[i].name)};
        out->ptr[i * FEF_ROW + 0x120] = (uint8_t)i;   // the rest of a row moves with it
    }
    return out;
}
static void show(size_t limit) {
    struct fef_vec v;
    dropped = 0;
    gone[0] = 0;
    assert(fef_search(&v, (void *)1, (void *)2, "hea", 3, limit, (void *)3, 1) == &v);
    for (size_t i = 0; i < v.len; i++) printf("%d ", v.ptr[i * FEF_ROW + 0x120]);
    printf("| asked %zu, dropped %s\n", asked, gone);
    free(v.ptr);
}
int main(int argc, char **argv) {
    assert(argc == 3);
    fef_orig = search;
    snprintf(fef_path, sizeof fef_path, "%s", argv[1]);
    show(4);                     // no favourites known
    snprintf(fef_path, sizeof fef_path, "%s", argv[2]);
    show(4);
    show(0);
    show(50);
    is_on = 0;
    show(4);
}
"""
)


def test_order():
    with tempfile.TemporaryDirectory() as d:
        file = pathlib.Path(d) / "favs.txt"
        file.write_text("100\n555000000000000002\nheadphones\nheart_eyes\n\n" + "x" * 200 + "\n", encoding="utf-8")
        for sanitizer in (None, "address"):
            out = run(CODE, pathlib.Path(d) / "none.txt", file, sanitizer=sanitizer)
            if out is None:
                continue
            assert out.splitlines() == [
                "0 1 2 3 | asked 4, dropped ",
                "2 5 6 0 | asked 5000, dropped 1 3 4 ",
                "2 5 6 0 1 3 4 | asked 0, dropped ",
                "2 5 6 0 1 3 4 | asked 5000, dropped ",
                "0 1 2 3 | asked 4, dropped ",
            ], out


if __name__ == "__main__":
    test_order()
    print("FavoriteEmojiFirst native ok")
