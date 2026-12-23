# SPDX-License-Identifier: GPL-3.0-or-later
"""Oneko: the address table, the pictures, and the cat's moves and redraws, with the C compiled on its own.
Also covers overlay.h and redraw.h's rd_after bookkeeping."""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native
from native_c import NATIVE, defines, function, run

SRC = (NATIVE.parent.parent / "plugins" / "oneko" / "native.c").read_text(encoding="utf-8")


def frames():
    """The pictures in native.c: {name: [rows]}."""
    out = {}
    for m in re.finditer(r"\[ONK_(\w+)\] = \{\n((?:\s+\"[^\"]*\",\n)+)", SRC):
        out[m.group(1)] = re.findall(r"\"([^\"]*)\"", m.group(2))
    return out


def test_native_oneko():
    p = check_native.native_plugins()["oneko"]
    assert p["name"] == "Oneko" and set(p["os"]) == {"linux", "windows", "mac"}
    for osname, tables in p["os"].items():
        t = tables["2.0.101989"]
        assert {"ONK_OVERLAYS", "ONK_MOUSE", "ONK_DIV_NEW", "ONK_STYLE_DEBUG"} <= set(t["fn"]), osname
        assert set(t["start"]) >= {"ONK_OVERLAYS"}, osname
    py = (ROOT / "plugins" / "oneko" / "plugin.py").read_text(encoding="utf-8")
    assert "RESTART_NEEDED = False" in py and "native_on(ONK_NAME)" in SRC
    for banned in ("oneko.gif", "githubusercontent", "http"):
        assert banned not in SRC, banned

    f = frames()
    assert set(f) == {"SIT", "SLEEP", "RUN1", "RUN2"}, f.keys()
    for name, rows in f.items():
        assert len(rows) == 14 and all(len(r) == 20 for r in rows), name
        assert set("".join(rows)) <= set(".owsp"), name

    HARNESS = r"""
    #include <stdio.h>
    #include <stdint.h>
    #include <string.h>
    %(defs)s
    enum { ONK_SIT, ONK_SLEEP, ONK_RUN1, ONK_RUN2, ONK_NFRAMES };
    %(frames)s
    static const char onk_keys[] = "owsp";
    struct onk_cat { float x, y; int frame, left; int running, placed; long long still; };
    %(spot)s
    %(sqrt)s
    %(step)s
    typedef void (*onk_put_fn)(void *ctx, int x, int y, int len, int colour);
    %(runs)s
    static int cells;
    static char grid[ONK_H][ONK_W + 1];
    static void put(void *ctx, int x, int y, int len, int colour) {
        (void)ctx; cells += len;
        for (int i = 0; i < len; i++) grid[y][x + i] = onk_keys[colour];
    }
    static void picture(int frame, int left) {
        memset(grid, '.', sizeof grid);
        for (int y = 0; y < ONK_H; y++) grid[y][ONK_W] = 0;
        cells = 0;
        int n = onk_runs(frame, left, put, NULL);
        int same = 1;
        for (int y = 0; y < ONK_H; y++)
            for (int x = 0; x < ONK_W; x++)
                same &= grid[y][x] == onk_frames[frame][y][left ? ONK_W - 1 - x : x];
        printf("runs %%d cells %%d same %%d\n", n, cells, same);
    }
    int main(void) {
        struct onk_cat c = {0};
        long long t = 1000;
        float tx, ty;
        printf("%%d\n", onk_step(&c, 300, 200, t));                  /* appears by the pointer */
        onk_spot(300, 200, &tx, &ty);
        printf("%%d %%d %%d\n", c.x == tx && c.y == ty, c.frame, c.running);
        printf("%%d\n", onk_step(&c, 310, 205, t += 80));           /* a small move: stays */
        int steps = 0, changed = 0, left = 0;
        onk_step(&c, 100, 200, t += 80);                            /* far to the left: runs */
        while (c.running && steps < 200) { changed += onk_step(&c, 100, 200, t += 80); steps++; left |= c.left; }
        onk_spot(100, 200, &tx, &ty);
        printf("%%d %%d %%d %%d\n", steps > 20 && steps < 40, changed == steps, left, c.frame);
        printf("%%d\n", c.x == tx && c.y == ty);
        printf("%%d\n", onk_step(&c, 100, 200, t += 7000));         /* not yet asleep */
        { int r = onk_step(&c, 100, 200, t += 1000); printf("%%d %%d\n", r, c.frame); }   /* asleep */
        printf("%%d\n", onk_step(&c, 100, 200, t += 60000));        /* asleep: no redraws */
        onk_step(&c, 500, 200, t += 80);
        printf("%%d %%d\n", c.running, c.left);                     /* wakes, runs right */
        for (int f = 0; f < ONK_NFRAMES; f++) { picture(f, 0); picture(f, 1); }
        return 0;
    }
    """
    m = re.search(r"static const char \*const onk_frames\[ONK_NFRAMES\]\[ONK_H\] = \{.*?\n\};", SRC, re.S)
    code = HARNESS % {
        "defs": defines(SRC, "ONK_W", "ONK_H", "ONK_PX", "ONK_STRIDE", "ONK_WAKE", "ONK_NAP_MS"),
        "frames": m.group(0),
        "spot": function(SRC, "onk_spot"),
        "sqrt": function(SRC, "onk_sqrt"),
        "step": function(SRC, "onk_step"),
        "runs": function(SRC, "onk_runs"),
    }
    out = run(code)
    if out is None:
        print("Oneko: table and pictures ok; no C compiler, C half skipped")
        return
    lines = out.splitlines()
    assert lines[:9] == ["1", "1 0 0", "0", "1 1 1 0", "1", "0", "1 1", "0", "1 0"], out
    pics = lines[9:]
    assert len(pics) == 8 and all(line.endswith("same 1") for line in pics), out
    cells = {name: sum(ch != "." for ch in "".join(rows)) for name, rows in f.items()}
    order = ["SIT", "SLEEP", "RUN1", "RUN2"]
    for k, name in enumerate(order):
        for side in (0, 1):
            runs, n = map(int, re.findall(r"runs (\d+) cells (\d+)", pics[2 * k + side])[0])
            assert n == cells[name] and runs < 80, (name, runs, n)

    # overlay.h: callbacks see only the main window's list (scope 0xff)
    ov = (NATIVE / "overlay.h").read_text(encoding="utf-8")
    OV = r"""
    #include <stdio.h>
    #include <stdint.h>
    #include <stddef.h>
    %(defs)s
    struct ov_vec { size_t cap; uint8_t *ptr; size_t len; };
    typedef void (*ov_list_cb)(struct ov_vec *v, void *window, void **cx);
    static ov_list_cb ov_list_cbs[OV_MAX_CBS];
    static int ov_nlist, calls;
    static void *orig(void *sret, void *a, void *b, uintptr_t scope, void *window, void **cx) {
        (void)a; (void)b; (void)scope; (void)window; (void)cx; ((struct ov_vec *)sret)->len = 1; return sret;
    }
    static void *(*ov_orig)(void *, void *, void *, uintptr_t, void *, void **) = orig;
    static void cb(struct ov_vec *v, void *window, void **cx) { (void)cx; calls += v->len == 1 && window == (void *)0x77; }
    %(hook)s
    int main(void) {
        struct ov_vec v = {0};
        ov_list_cbs[ov_nlist++] = cb; ov_list_cbs[ov_nlist++] = cb;
        ov_overlays_hook(&v, 0, 0, 0xff, (void *)0x77, NULL);
        ov_overlays_hook(&v, 0, 0, 2, (void *)0x77, NULL);
        printf("%%d\n", calls);
        return 0;
    }
    """
    out = run(OV % {"defs": defines(ov, "OV_MAIN_SCOPE", "OV_MAX_CBS"), "hook": function(ov, "ov_overlays_hook")})
    assert out.split() == ["2"], out

    # redraw.h: rd_after's bookkeeping (a call due runs once, the sooner time wins)
    rd = (NATIVE / "redraw.h").read_text(encoding="utf-8")
    RD = r"""
    #include <stdio.h>
    static long long now_ms;
    static long long oncord_now_ms(void) { return now_ms; }
    typedef void (*rd_tick_fn)(void);
    %(defs)s
    static struct { rd_tick_fn fn; long long at; } rd_later[RD_MAX_AFTER];
    %(run)s
    %(note)s
    static int a, b;
    static void fa(void) { a++; }
    static void fb(void) { b++; rd_note_later(50, fb); }
    int main(void) {
        rd_note_later(100, fa); rd_note_later(40, fa); rd_note_later(80, fb);
        now_ms = 39; long long next = rd_run_later(now_ms);
        printf("%%lld %%d %%d\n", next, a, b);
        now_ms = 40; next = rd_run_later(now_ms);
        printf("%%lld %%d %%d\n", next, a, b);
        now_ms = 80; next = rd_run_later(now_ms);
        printf("%%lld %%d %%d\n", next, a, b);
        return 0;
    }
    """
    out = run(
        RD
        % {
            "defs": defines(rd, "RD_MAX_AFTER"),
            "run": function(rd, "rd_run_later"),
            "note": function(rd, "rd_note_later"),
        }
    )
    assert out.splitlines() == ["40 0 0", "80 1 0", "130 1 1"], out
    print("Oneko: table, pictures, the cat's moves and redraws, overlay.h and rd_after ok")


if __name__ == "__main__":
    test_native_oneko()
