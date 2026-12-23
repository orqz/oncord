# SPDX-License-Identifier: GPL-3.0-or-later
"""GifPaste and composer.h: the table on every OS, which links are typed and which are left to Phoenix's
send, and composer_insert's closure, run by a stand-in that does what Phoenix's callback does (takes the
String out of the first word, types its bytes, sets the flag behind the third)."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native
from native_c import NATIVE, defines, function, run


def test_native_gif_paste():
    p = check_native.native_plugins()["gif_paste"]
    assert p["name"] == "GifPaste" and set(p["os"]) == {"linux", "windows", "mac"}
    for osname, tables in p["os"].items():
        t = tables["2.0.101989"]
        assert set(t["fn"]) == {"GP_SEND", "GP_UPDATE", "GP_INSERT", "GP_DROP_GIF", "GP_DROP_TEXT"} and set(
            t["start"]
        ) == {"GP_SEND"}, osname
        assert set(t["data"]) == {"GP_NAME", "GP_VTABLE", "GP_EDITOR"} and t["data"]["GP_NAME"][1] == 0x36, osname
        assert t["fn"]["GP_INSERT"][1] > 0x40, f"{osname}: the insert callback is checked whole"
        assert t["fn"]["GP_DROP_GIF"][1] != 0x40 and t["fn"]["GP_DROP_TEXT"][1] != 0x40, (
            f"{osname}: drops checked whole"
        )

    src = (NATIVE.parent.parent / "plugins" / "gif_paste" / "native.c").read_text(encoding="utf-8")
    comp = (NATIVE / "composer.h").read_text(encoding="utf-8")
    py = (ROOT / "plugins" / "gif_paste" / "plugin.py").read_text(encoding="utf-8")
    assert "RESTART_NEEDED = False" in py and 'native_on("GifPaste")' in src
    assert "return;" in function(src, "gp_send"), "an inserted link isn't sent"

    HARNESS = r"""
    #include <stdio.h>
    #include <stdint.h>
    #include <string.h>
    static uintptr_t base;
    #define RAW(p) ((void *)(p))
    #define NATIVE_AT(b, i) ((void *)(base + (b)->fn[i].addr))
    #define NATIVE_DATA(b, i) ((const void *)(base + (b)->data[i].addr))
    struct native_fn { uintptr_t addr; size_t len; uint64_t fnv; };
    struct native_build { struct native_fn fn[4]; struct native_fn data[3]; };
    #define NATIVE_MAC 0
    %(defs)s
    %(gptext)s
    typedef void (*gp_drop_fn)(void *);
    static char dropped[64];
    static void d_gif(void *p) { strcat(dropped, "G"); strcat(dropped, (char *)p + 8); }
    static void d_text(void *p) { strcat(dropped, "T"); strcat(dropped, (char *)p + 8); }
    %(drop)s
    struct composer_string { size_t cap; const char *ptr; size_t len; };
    typedef void (*composer_update_fn)(void *, void *, const char *, size_t, void *, const void *);
    static char typed[256]; static void *seen_entity; static size_t seen_len;
    static void fake_cb(void) {}
    /* GPUI's update running Phoenix's callback: */
    static void fake_update(void *app, void *entity, const char *name, size_t len, void *closure, const void *vt) {
        void **c = closure;
        struct composer_string **opt = c[0];
        struct composer_string *s = *opt; *opt = NULL;          /* taken */
        if (!s || c[1] != entity || !app || len != 0x36 || strncmp(name, "mana", 4)) return;
        memcpy(typed, s->ptr, s->len); typed[s->len] = 0;
        seen_entity = entity; seen_len = len; (void)vt;
        *(uint8_t *)c[2] = 1;
    }
    %(vtok)s
    %(offset)s
    %(insert)s
    int main(void) {
        static char name[0x40] = "mana_gpui::components::rich_text::state::RichTextState";
        static uintptr_t vtable[5];
        static uint8_t pane[0x2000];
        static const uint8_t editor[7] = {0x48, 0x8d, 0xb7, 0x90, 0x1a, 0, 0};   /* lea rsi, [rdi + 0x1a90] */
        base = 0;
        vtable[1] = 0x18; vtable[2] = 8; vtable[4] = (uintptr_t)fake_cb;
        struct native_build b = {{{0}, {(uintptr_t)fake_update}, {(uintptr_t)fake_cb}}, {{(uintptr_t)name}, {(uintptr_t)vtable}, {(uintptr_t)editor}}};
        #define GP(app_, text_, n_) composer_insert(&b, 1, 2, 0, 1, 2, (void *)(app_), pane, text_, n_)
        char out[64];
        printf("%%zu %%zu %%zu %%zu %%zu\n", gp_text(out, sizeof out, "https://tenor.com/view/x", 24),
               gp_text(out, sizeof out, "ftp://x/y", 9), gp_text(out, sizeof out, "https://a b", 11),
               gp_text(out, 10, "https://tenor.com/view/x", 24), gp_text(out, sizeof out, NULL, 3));
        gp_text(out, sizeof out, "http://g.if/a", 13);
        printf("[%%s]\n", out);
        int ok = GP(1, "<@42> ", 6);
        printf("%%d [%%s] %%d\n", ok, typed, seen_entity == pane + 0x1a90);
        vtable[4] = 0;                                     /* someone else's vtable: nothing typed */
        printf("%%d\n", GP(1, "x", 1));
        struct { int64_t w; char s[8]; } gif = {0, "g"}, txt = {0, "c"}, none = {-1, "n"}, link = {0, "l"};
        gp_drop(d_gif, d_text, &link, &txt, &gif); strcat(dropped, "|");
        gp_drop(d_gif, d_text, &link, &none, &gif);
        printf("%%s\n", dropped);
        return 0;
    }
    """
    code = HARNESS % {
        "defs": defines(src, "GP_MAX") + "\n" + defines(comp, "COMPOSER_NAME_LEN"),
        "gptext": function(src, "gp_text"),
        "drop": function(src, "gp_drop"),
        "vtok": function(comp, "composer_vtable_ok"),
        "offset": function(comp, "composer_offset"),
        "insert": function(comp, "composer_insert"),
    }
    out = run(code)
    if out is None:
        print("GifPaste: table ok; no C compiler, C half skipped")
    else:
        lines = out.splitlines()
        assert lines[0].split() == ["25", "0", "0", "0", "0"], lines
        assert lines[1] == "[http://g.if/a ]", lines
        assert lines[2] == "1 [<@42> ] 1", lines
        assert lines[3] == "0", lines
        assert lines[4] == "GgTcTl|GgTl", lines
        print("GifPaste: table ok, links typed with a space, the insert closure as Phoenix's")


if __name__ == "__main__":
    test_native_gif_paste()
