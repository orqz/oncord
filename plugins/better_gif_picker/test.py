# SPDX-License-Identifier: GPL-3.0-or-later
"""BetterGifPicker: the address table on every OS, and native.c compiled against a stand-in for Phoenix's
handler.

The stand-in opens like Phoenix on Windows: a new view on the front page each time, messages 6 and 10 arriving by
themselves, and tiles that come later at the first opening but are there at once at the next.
"""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native
from native_c import NATIVE, defines, function, run


def test_native_better_gif_picker():
    p = check_native.native_plugins()["better_gif_picker"]
    assert p["name"] == "BetterGifPicker" and set(p["os"]) == {"linux", "windows", "mac"}
    for osname, tables in p["os"].items():
        t = tables["2.0.101989"]
        assert set(t["fn"]) == {"BGP_HANDLE", "BGP_TILE", "BGP_KIND"} and set(t["start"]) == {"BGP_HANDLE"}, osname

    src = (NATIVE.parent.parent / "plugins" / "better_gif_picker" / "native.c").read_text(encoding="utf-8")
    addr = (NATIVE.parent.parent / "plugins" / "better_gif_picker" / "native.addr.h").read_text(encoding="utf-8")
    py = (ROOT / "plugins" / "better_gif_picker" / "plugin.py").read_text(encoding="utf-8")
    assert "RESTART_NEEDED = False" in py and 'native_on("BetterGifPicker")' in src
    assert "#define BGP_PAGE 0x480" in addr and "0x4d7" not in addr + src

    HARNESS = r"""
    #include <stdio.h>
    #include <stdint.h>
    #include <string.h>
    %(defs)s
    static int on = 1, calls;
    static int native_on(const char *name) { (void)name; return on; }
    static uint8_t view[0x490] __attribute__((aligned(8)));
    static uint8_t list[3 * BGP_TILE_SIZE];
    static uint8_t tiles[0x28] __attribute__((aligned(8)));
    /* Phoenix-shaped stand-in: Back goes to the front page, a tile click to
       what the tile is; 6 and 10 change nothing */
    static void handle(void *v, const void *msg, void *cx) {
        const uint8_t *m = msg; uint8_t *p = v;
        (void)cx; calls++;
        if (m[0] == BGP_MSG_BACK) p[BGP_PAGE] = BGP_PAGE_FRONT;
        if (m[0] == BGP_MSG_TILE) {
            uint64_t i = *(const uint64_t *)(m + 8);
            uint8_t k = list[i * BGP_TILE_SIZE + BGP_TILE_KIND];
            p[BGP_PAGE] = k == 0 ? 1 : k == 1 ? 0 : 5;
        }
    }
    typedef void (*bgp_handle_fn)(void *view, const void *msg, void *cx);
    static bgp_handle_fn bgp_orig = handle;
    %(tile)s
    %(seen)s
    %(detour)s
    static struct { void *app; uint64_t id; } cx;
    static void open_view(uint64_t id, int with_tiles, int fav_at) {
        memset(view, 0, sizeof view);
        view[BGP_PAGE] = BGP_PAGE_FRONT;
        memset(list, 0xee, sizeof list);
        for (int i = 0; i < 3; i++) list[i * BGP_TILE_SIZE + BGP_TILE_KIND] = i == fav_at ? 0 : 1 + i %% 2;
        *(uint8_t **)(tiles + BGP_TILES_PTR) = list;
        *(size_t *)(tiles + BGP_TILES_LEN) = 3;
        *(uint8_t **)(view + BGP_TILES) = with_tiles ? tiles : NULL;
        cx.id = id; calls = 0;
    }
    static void say(uint8_t kind) { uint64_t m[4] = {kind, 0}; bgp_handle(view, m, &cx); }
    static void show(void) { printf("%%d %%d\n", view[BGP_PAGE], calls); }
    int main(void) {
        open_view(0x100000001, 0, 1);
        say(6); show();                                  /* no tiles yet: front page */
        *(uint8_t **)(view + BGP_TILES) = tiles;
        say(10); show();                                 /* tiles: favourites, by the tile's message */
        say(BGP_MSG_BACK); say(10); show();              /* Back stays on the front page */
        open_view(0x100000002, 1, 0);                    /* the next opening, same address */
        say(10); say(6); show();
        open_view(0x100000003, 0, 0);
        say(BGP_MSG_SEARCH); *(uint8_t **)(view + BGP_TILES) = tiles; say(10); show();   /* searched first */
        open_view(0x100000004, 1, 0);
        say(BGP_MSG_TILE); show();                       /* clicked a tile itself: no second message */
        open_view(0x100000005, 1, -1);
        say(10); show();                                 /* no Favorites tile */
        on = 0; open_view(0x100000006, 1, 2);
        say(10); on = 1; say(10); show();                /* seen while off */
        printf("%%ld\n", bgp_favorites_tile(NULL));
        return 0;
    }
    """
    code = HARNESS % {
        "defs": defines(
            addr,
            "BGP_PAGE",
            "BGP_PAGE_FRONT",
            "BGP_TILES",
            "BGP_TILES_PTR",
            "BGP_TILES_LEN",
            "BGP_TILE_SIZE",
            "BGP_TILE_KIND",
            "BGP_KIND_FAVORITES",
            "BGP_CX_ID",
            "BGP_MSG_SEARCH",
            "BGP_MSG_BACK",
            "BGP_MSG_TILE",
            "BGP_MSG_SIZE",
        ),
        "tile": function(src, "bgp_favorites_tile"),
        "seen": "#define BGP_SEEN 16\nstatic struct { uint64_t id; uint8_t done; } bgp_seen[BGP_SEEN];\n"
        "static unsigned bgp_next;\n" + function(src, "bgp_slot"),
        "detour": function(src, "bgp_handle"),
    }
    assert "static struct { uint64_t id; uint8_t done; } bgp_seen[BGP_SEEN];" in " ".join(src.split())
    out = run(code)
    if out is None:
        print("BetterGifPicker: table ok; no C compiler, C half skipped")
        return
    assert out.splitlines() == ["255 1", "1 3", "255 5", "1 3", "255 2", "1 1", "255 1", "255 2", "-1"], out
    print("BetterGifPicker: table ok; a new view with tiles gets the Favorites tile's message, once")


if __name__ == "__main__":
    test_native_better_gif_picker()
