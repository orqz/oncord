# SPDX-License-Identifier: GPL-3.0-or-later
"""StickerPaste's two hooks, compiled on their own: on, a picked sticker always waits; off, Phoenix decides."""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import native_c  # noqa: E402

CODE = r"""
#include <assert.h>
#include <stdint.h>
#include <string.h>
#define LOG(...) ((void)0)
struct native_build { int unused; };
enum { SP_CHAT, SP_POST };
static int on;
static int native_on(const char *name) { return on && !strcmp(name, "StickerPaste"); }
static void *phoenix[2];
#define native_hook(b, i, f) ((void)(b), (void)(f), phoenix[i])
#define NATIVE_PLUGIN(var, name, builds, nfn, ndata, install) typedef int var##_done
%s
static int asked;
static uint32_t chat(void *store, uint64_t channel, uint32_t place, const char *text, size_t len) {
    asked++;
    assert(store == &asked && channel == 11 && place == 1 && !strcmp(text, "hi") && len == 2);
    return 0;
}
static uint32_t post(void *store, uint64_t channel, uint32_t kind, uint32_t place, const char *text, size_t len) {
    asked++;
    assert(store == &asked && channel == 11 && kind == 2 && place == 0 && !strcmp(text, "hi") && len == 2);
    return 1;
}
int main(void) {
    phoenix[SP_CHAT] = (void *)chat, phoenix[SP_POST] = (void *)post;
    sp_install(NULL);
    assert(!sp_chat(&asked, 11, 1, "hi", 2) && sp_post(&asked, 11, 2, 0, "hi", 2) && asked == 2);
    on = 1;
    assert(sp_chat(&asked, 11, 0, "", 0) == 1 && sp_post(&asked, 11, 2, 0, "", 0) == 1 && asked == 2);
    puts("ok");
}
"""


def test_hooks():
    src = (ROOT / "plugins/sticker_paste/native.c").read_text(encoding="utf-8")
    src = re.sub(r"^#(include|undef|define) .*\n", "", src, flags=re.M)
    assert native_c.run(CODE % src, sanitizer=None) in (None, "ok\n")


if __name__ == "__main__":
    test_hooks()
    print("StickerPaste ok")
