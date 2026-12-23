# SPDX-License-Identifier: GPL-3.0-or-later
"""JumpToTop's native.c: its table agrees with the plugins that use the same functions, and it only
takes a real handle of the workspace from the pins button."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native
from native_c import function, run

SRC = (ROOT / "plugins" / "jump_to_top" / "native.c").read_text(encoding="utf-8")


def test_native_jump_to_top_table():
    plugins = check_native.native_plugins()
    p, st = plugins["jump_to_top"], plugins["send_timestamps"]
    assert p["name"] == "JumpToTop" and set(p["os"]) == {"linux", "windows", "mac"}
    for osname, tables in p["os"].items():
        t, s = tables["2.0.101989"], st["os"][osname]["2.0.101989"]
        for mine, theirs in {
            "JT_NEW": "CB_NEW",
            "JT_INTO_ANY": "CB_INTO_ANY",
            "JT_TIP": "CB_TIP",
            "JT_UPGRADE": "ST_UPGRADE",
            "JT_DROP": "ST_DROP",
            "JT_UPDATE": "ST_UPDATE",
        }.items():
            assert t["fn"][mine] == s["fn"][theirs], (osname, mine)
        assert list(t["start"]) == ["JT_PINS"], osname
        assert t["data"]["JT_NAME"][1] == 0x2F, osname


def test_native_jump_to_top_find():
    out = run(
        r"""
    #include <stdio.h>
    #include <stdint.h>
    #include <string.h>
    #define CP_HANDLE 32
    #define JT_P_CLICK 0x38
    #define JT_SCAN 0x80
    #define JT_WINDOWS 4
    struct cb_rc { uint64_t strong, weak, which; };
    static struct jt_window { struct cb_rc rc; uint8_t workspace[CP_HANDLE]; } jt_windows[JT_WINDOWS];
    static const uint8_t TYPE[16] = "workspace-type!";
    static struct { void *b; } jt_rows;
    #define NATIVE_DATA(b, i) ((void)(b), TYPE)
    static int cp_handle_ok(const uint8_t *h) { return h[0] == 0x5a; }
    static int mem_read(void *to, const void *from, size_t n) {
        if ((uintptr_t)from < 0x1000) return 0;
        memcpy(to, from, n); return 1;
    }
    """
        + function(SRC, "jt_window")
        + function(SRC, "jt_find")
        + r"""
    static int find(uint64_t *closure) {
        uint8_t props[0x50] = {0};
        memcpy(props + JT_P_CLICK, &closure, 8);
        struct jt_window *w = jt_find(props);
        return w ? (int)(w - jt_windows) : -1;
    }
    int main(void) {
        uint64_t c[16] = {1, 1};
        printf("%d %d %d ", find(NULL), find((uint64_t *)8), find(c));
        memcpy(c + 4, TYPE, 16);
        printf("%d ", find(c));                       /* the type alone isn't enough */
        c[2] = 0x5a;
        printf("%d %d ", find(c), find(c));           /* the same window keeps its place */
        c[2] = 0x15a;
        printf("%d ", find(c));                       /* another window has its own */
        c[2] = 0x5a;
        printf("%d ", find(c));
        memset(c + 2, 0, sizeof c - 16);
        c[12] = 0x25a; memcpy(c + 14, TYPE, 16);
        printf("%d\n", find(c));                      /* the last place it can be */
        return 0;
    }
    """
    )
    assert out.split() == ["-1", "-1", "-1", "-1", "0", "0", "1", "0", "2"], out


if __name__ == "__main__":
    test_native_jump_to_top_table()
    test_native_jump_to_top_find()
    print("JumpToTop native ok")
