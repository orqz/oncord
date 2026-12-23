# SPDX-License-Identifier: GPL-3.0-or-later
"""BetterUploadButton: the address table on every OS (chat_pane.h's rows must match QuickReply's), when a
popover build opens the file picker, and the build itself against stand-ins for Phoenix's functions."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native
from native_c import NATIVE, defines, function, run


def test_native_better_upload_button():
    plugins = check_native.native_plugins()
    p, qr = plugins["better_upload_button"], plugins["quick_reply"]
    assert p["name"] == "BetterUploadButton" and set(p["os"]) == {"linux", "windows", "mac"}
    for osname, tables in p["os"].items():
        t, q = tables["2.0.101989"], qr["os"][osname]["2.0.101989"]
        shared = {k: v for k, v in q["fn"].items() if k.startswith("CP_")}
        assert shared, "chat_pane.h's rows"
        for name, row in shared.items():
            assert t["fn"][name] == row, (osname, name)
        assert (
            all(t["start"][k] == v for k, v in q["start"].items() if k in shared)
            and q["data"].items() <= t["data"].items()
        ), osname
        for name in ("BUB_BUILD_A", "BUB_BUILD_B", "BUB_OPEN"):
            assert t["fn"][name][1] != 0x40, (osname, name, "checked whole")
        assert {"BUB_BUILD_A", "BUB_BUILD_B"} <= set(t["start"]), osname
    src = (NATIVE.parent.parent / "plugins" / "better_upload_button" / "native.c").read_text(encoding="utf-8")
    py = (ROOT / "plugins" / "better_upload_button" / "plugin.py").read_text(encoding="utf-8")
    assert 'native_on("BetterUploadButton")' in src and "NATIVE = True" in py and "RESTART_NEEDED = False" in py
    assert "return 0;                    // the press goes on" in src, "never takes an event"

    HARNESS = r"""
    #include <stdio.h>
    #include <stdint.h>
    #include <string.h>
    static int opened, gone;
    #define LOG(fmt, what) (strstr(what, "opened") ? opened++ : gone++)
    #define CP_TAG_KEY_DOWN 7
    #define CP_KEY_PTR 0x10
    #define CP_KEY_LEN 0x18
    #define CP_TAG_MOUSE_DOWN 10
    #define CP_MOUSE_BUTTON 0x18
    #define CP_MOUSE_SHIFT 0x1b
    #define CP_LEFT 2
    #define CODE(p) ((void *)(p))
    #define CALL_OUT(f, out, ...) (f)((out), __VA_ARGS__)
    struct native_fn { uintptr_t addr; size_t len; uint64_t fnv; };
    struct native_build { struct native_fn fn[16]; };
    #define NATIVE_AT(b, i) CODE((b)->fn[i].addr)
    enum { CP_ERR_DROP = 6, BUB_BUILD_A = 7, BUB_BUILD_B, BUB_OPEN, BUB_EMPTY, BUB_INTO, BUB_FREE_B };
    static long long now_ms;
    static long long oncord_now_ms(void) { return now_ms; }
    static int on = 1;
    static int native_on(const char *n) { return on && !strcmp(n, "BetterUploadButton"); }
    %(defs)s
    typedef void *(*bub_build_fn)(void *out, uint8_t *closure, void *window, void *cx);
    typedef void *(*bub_open_fn)(uint8_t *weak, void **app, void *zst, void *window);
    typedef void (*bub_err_drop_fn)(void **err);
    typedef void (*bub_empty_fn)(void *tmp, const void *elem);
    typedef void *(*bub_into_fn)(void *out, void *tmp);
    typedef void (*bub_free_fn)(uint8_t *closure);
    struct bub_press { uint64_t n; long long at; uint8_t shift, menu, in_menu; long long closed; };
    struct bub_used { uint64_t press; long long last; uint8_t spent; };
    %(decide)s
    static struct bub_press bub_press;
    static struct bub_used bub_used;
    static struct native_build B;
    static const struct native_build *bub_b = &B;
    static bub_build_fn bub_orig[2];
    static const uint8_t ELEM[8] = "empty!!";
    static const uint8_t *bub_elem = ELEM;
    %(event)s
    %(build)s
    /* stand-ins */
    static uint8_t closure[0x48]; static char log_[256]; static int fail_open;
    static void *WINDOW = (void *)0x777, *APP = (void *)0xa99;
    static void *menu(void *out, uint8_t *c, void *w, void *cx) { (void)c; (void)w; (void)cx; strcat(log_, "menu "); memcpy(out, "MENU", 5); return out; }
    static void *open_(uint8_t *weak, void **app, void *zst, void *w) {
        int ok = weak == closure && *app == APP && zst == closure + 0x40 && w == WINDOW;
        strcat(log_, ok ? "open " : "open-BAD ");
        return fail_open ? (void *)0xe11 : NULL;
    }
    static void err_drop(void **e) { strcat(log_, *e == (void *)0xe11 ? "drop-err " : "drop-BAD "); }
    static void empty(void *tmp, const void *elem) { memcpy(tmp, elem, 8); }
    static void *into(void *out, void *tmp) { memcpy(out, tmp, 8); strcat(log_, "empty "); return out; }
    static void free_b(uint8_t *c) { strcat(log_, c == closure ? "free " : "free-BAD "); }
    static int closed = 1;   /* the menu was closed before each press */
    static void press(int button, int shift, long long at) {
        if (closed) bub_press.menu = 0;
        uint8_t ev[0x40] = {0}; uint32_t tag = CP_TAG_MOUSE_DOWN; memcpy(ev, &tag, 4);
        ev[CP_MOUSE_BUTTON] = button; ev[CP_MOUSE_SHIFT] = shift; now_ms = at;
        printf("%%d", bub_event(WINDOW, ev, APP));
    }
    static void escape(void) {
        uint8_t ev[0x40] = {0}; uint32_t tag = CP_TAG_KEY_DOWN; memcpy(ev, &tag, 4);
        const char *key = "escape"; size_t len = 6;
        memcpy(ev + CP_KEY_PTR, &key, sizeof key); memcpy(ev + CP_KEY_LEN, &len, sizeof len);
        printf("%%d", bub_event(WINDOW, ev, APP));
    }
    static void build(int which, long long at) {
        char out[16] = {0}; now_ms = at; log_[0] = 0;
        (which ? bub_build_b : bub_build_a)(out, closure, WINDOW, APP);
        printf("[%%s%%s] ", log_, out);
    }
    int main(void) {
        B.fn[CP_ERR_DROP].addr = (uintptr_t)err_drop; B.fn[BUB_OPEN].addr = (uintptr_t)open_;
        B.fn[BUB_EMPTY].addr = (uintptr_t)empty; B.fn[BUB_INTO].addr = (uintptr_t)into; B.fn[BUB_FREE_B].addr = (uintptr_t)free_b;
        bub_orig[0] = bub_orig[1] = menu;
        build(0, 100);                       /* no press yet: the menu */
        press(CP_LEFT, 0, 1000); printf(" ");
        build(0, 1050); build(0, 1100);      /* opens once, then stays empty */
        press(CP_LEFT, 0, 2000); printf(" ");
        build(1, 2050);                      /* B: opens, and drops its closure */
        press(CP_LEFT, 1, 3000); printf(" ");
        build(0, 3050);                      /* Shift: the menu */
        press(CP_LEFT, 0, 4000); printf(" ");
        build(0, 4000 + BUB_RECENT + 1);     /* long after the press: the menu */
        press(1, 0, 9000); printf(" ");
        build(0, 9050);                      /* a right press doesn't count */
        printf("\n");
        press(CP_LEFT, 0, 6000); fail_open = 1; build(1, 6010); fail_open = 0;
        press(CP_LEFT, 0, 7000); on = 0; build(0, 7010); on = 1;
        printf("\n");
        /* the used press expires: a later popover with no new press gets the menu */
        press(CP_LEFT, 0, 10000); build(0, 10010); build(0, 10500);   /* open, same popover */
        build(0, 10500 + BUB_GONE + 1);                               /* builds stopped: menu */
        build(0, 11600); build(0, 11700);                             /* and stays the menu */
        /* B's hook failed, A's is in: A leaves the menu alone */
        press(CP_LEFT, 0, 20000); bub_orig[1] = NULL; build(0, 20010); bub_orig[1] = menu;
        printf("\n%%d %%d\n", opened, gone);
        /* a press in the open menu opens no picker, also with a submenu's; the next one on + does */
        closed = 0; bub_press.menu = 0;
        press(CP_LEFT, 1, 30000); build(0, 30010); press(CP_LEFT, 0, 31000); build(0, 31010);
        build(0, 31000 + BUB_CLOSING + 1); press(CP_LEFT, 0, 32000); build(0, 32010);
        press(CP_LEFT, 0, 33000); build(0, 33010); printf("\n");
        /* closed with Escape: the next press counts */
        press(CP_LEFT, 1, 40000); build(0, 40010); now_ms = 40700; escape(); build(0, 40750); press(CP_LEFT, 0, 41000); build(0, 41010); printf("\n");
        return 0;
    }
    """
    code = (
        HARNESS
        % {
            "defs": defines(src, "BUB_RECENT", "BUB_GONE", "BUB_CLOSING"),
            "decide": function(src, "bub_decide"),
            "event": function(src, "bub_event"),
            "build": function(src, "bub_build"),
        }
        + "\n"
    )
    code = code.replace("%(build)s", "")
    code = code.replace(
        "    /* stand-ins */",
        "    static void *bub_build_a(void *o, uint8_t *c, void *w, void *x);\n"
        "    static void *bub_build_b(void *o, uint8_t *c, void *w, void *x);\n    /* stand-ins */",
    )
    code += function(src, "bub_build_a") + "\n" + function(src, "bub_build_b") + "\n"
    out = run(code)
    if out is None:
        print("BetterUploadButton: table ok; no C compiler, C half skipped")
        return
    lines = out.splitlines()
    assert lines[0].split() == [
        "[menu",
        "MENU]",
        "0",
        "[open",
        "empty",
        "empty!!]",
        "[empty",
        "empty!!]",
        "0",
        "[open",
        "empty",
        "free",
        "empty!!]",
        "0",
        "[menu",
        "MENU]",
        "0",
        "[menu",
        "MENU]",
        "0",
        "[menu",
        "MENU]",
    ], lines
    assert lines[1].split() == ["0[open", "drop-err", "empty", "free", "empty!!]", "0[menu", "MENU]"], lines
    assert lines[2].split()[:-2] == [
        "0[open",
        "empty",
        "empty!!]",
        "[empty",
        "empty!!]",
        "[menu",
        "MENU]",
        "[menu",
        "MENU]",
        "[menu",
        "MENU]",
    ], lines
    assert lines[2].split()[-2:] == ["0[menu", "MENU]"], lines  # only one builder hooked: Phoenix's menu
    assert lines[3] == "3 1", lines  # three pickers opened, one pane gone
    menu, picker = "[menu MENU]", "[open empty empty!!]"
    assert lines[4].split() == f"0{menu} 0{menu} {menu} 0{menu} 0{picker}".split(), lines
    assert lines[5].split() == f"0{menu} 0{menu} 0{picker}".split(), lines
    print("BetterUploadButton: table ok; picker once per plain press, menu otherwise; B's closure dropped")


if __name__ == "__main__":
    test_native_better_upload_button()
