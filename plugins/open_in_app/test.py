# SPDX-License-Identifier: GPL-3.0-or-later

import os
import pathlib
import re
import struct
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native
from native_c import NATIVE, defines, function, run

p = check_native.native_plugins()["open_in_app"]
assert p["name"] == "OpenInApp" and set(p["os"]) == {"linux", "windows", "mac"}
for osname, tables in p["os"].items():
    t = tables["2.0.101989"]
    assert set(t["fn"]) == {"OIA_HAND"} == set(t["start"]), osname
    assert not t["data"] and not t["patch"], osname

src = (NATIVE.parent.parent / "plugins" / "open_in_app" / "native.c").read_text(encoding="utf-8")
py = (ROOT / "plugins" / "open_in_app" / "plugin.py").read_text(encoding="utf-8")
assert "RESTART_NEEDED = False" in py and "ENABLED_BY_DEFAULT = False" in py
keys = re.findall(r'"(\w+)"', src.split("keys[] = {")[1].split("};")[0])
assert keys == ["spotify", "steam", "epic", "tidal", "itunes"]
for k in keys:
    assert re.search(rf'"{k}": \{{\s*"type": "bool"', py), k
assert "native_on(OIA_NAME)" in src and "oia_orig(cx, oia_buf, n, secs, nanos)" in src
assert "oia_orig(cx, url, len, secs, nanos)" in src

work = pathlib.Path(os.environ.get("ONCORD_PHX_DIR", pathlib.Path.home() / "Downloads/oncord-work-unzip/oncord-work"))
bins = {
    "linux": work / "dl-phx-linux/discord-phoenix",
    "windows": work / "dl-phx-win/Discord.exe",
    "mac": work / "dl-phx-mac/Discord",
}
REFUSED = b"refused to hand a link to the OS handler"
checked = []
for osname, path in bins.items():
    if not path.exists():
        continue
    fh = open(path, "rb")
    m = check_native.mmap.mmap(fh.fileno(), 0, access=check_native.mmap.ACCESS_READ)
    loads = {"linux": check_native.elf_loads, "windows": check_native.pe_loads, "mac": check_native.macho_loads}[
        osname
    ](m)

    def read(va, n, loads=loads, m=m):
        for v, o, sz in loads:
            if v <= va and va + n <= v + sz:
                return m[o + va - v : o + va - v + n]
        return b""

    def va_of(off, loads=loads):
        for v, o, sz in loads:
            if o <= off < o + sz:
                return v + off - o

    hand = p["os"][osname]["2.0.101989"]["fn"]["OIA_HAND"][0]
    if osname == "mac":  # the open wrapper (the time first, then a tail call): "b hand-off" as its last word
        wrap = 0x10A6E0820
        w = struct.unpack_from("<I", read(wrap + 0x40, 4))[0]
        off = w & 0x3FFFFFF
        assert w >> 26 == 0b000101 and wrap + 0x40 + 4 * (off - ((off >> 25) << 26)) == hand, osname
        checked.append(osname)
        continue
    body = read(hand, 0x40)
    i = body.index(b"\xe8") if osname == "windows" else body.index(b"\xff\x15")
    if osname == "windows":
        check = hand + i + 5 + struct.unpack_from("<i", body, i + 1)[0]
    else:  # through a pointer slot whose R_X86_64_RELATIVE relocation names the check
        slot = hand + i + 6 + struct.unpack_from("<i", body, i + 2)[0]
        at = m.find(struct.pack("<QQ", slot, 8))
        assert at >= 0, osname
        check = struct.unpack_from("<q", m, at + 16)[0]
    text = va_of(m.find(REFUSED))
    cb = read(check, 0x2A0)
    leas = {
        check + j + 7 + struct.unpack_from("<i", cb, j + 3)[0]
        for j in range(len(cb) - 7)
        if cb[j] in (0x48, 0x4C) and cb[j + 1] == 0x8D and cb[j + 2] & 0xC7 == 0x05
    }
    assert text in leas, osname
    checked.append(osname)

HARNESS = r"""
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#define OIA_NAME "OpenInApp"
%(defs)s
static char state_path[512];
%(fns)s
int main(int argc, char **argv) {
    const char *what = argv[1];
    if (!strcmp(what, "rw")) {
        char out[2048], url[2048] = "";
        FILE *f = fopen(argv[3], "rb");   /* the URL's bytes, as given: no code page in between */
        size_t len = f ? fread(url, 1, sizeof url - 1, f) : 0;
        if (f) fclose(f);
        size_t n = oia_rewrite(url, len, atoi(argv[2]), out, sizeof out);
        printf("%%s\n", n ? out : "-");
        return 0;
    }
    if (!strcmp(what, "bool")) {
        snprintf(state_path, sizeof state_path, "%%s", argv[2]);
        printf("%%d\n", oia_read_bool(argv[3], atoi(argv[4])));
        return 0;
    }
    (void)argc;
    return 1;
}
"""
code = HARNESS % {
    "defs": defines(src, "OIA_MAX"),
    "fns": "enum { OIA_SPOTIFY = 1, OIA_STEAM = 2, OIA_EPIC = 4, OIA_TIDAL = 8, OIA_ITUNES = 16 };\n"
    + "\n".join(
        function(src, f)
        for f in ("oia_lower_eq", "oia_segment", "oia_one_of", "oia_slug", "oia_rewrite", "oia_read_bool")
    ),
}
URL_FILE = pathlib.Path(tempfile.mkdtemp()) / "url"


def rw(url, apps=31):
    URL_FILE.write_bytes(url.encode())
    return run(code, "rw", str(apps), URL_FILE).strip()


if run(code, "bool", URL_FILE, "steam", "1") is None:
    print("OpenInApp: table ok; no C compiler, C half skipped")
    sys.exit(0)

assert rw("https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC?si=abc") == "spotify:track:4uLU6hMCjMI75M1A2tKUQC"
assert rw("https://open.spotify.com/intl-de/album/1ATL5GLyefJaxhQzSPVrLX") == "spotify:album:1ATL5GLyefJaxhQzSPVrLX"
assert rw("HTTPS://Open.Spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M#x") == "spotify:playlist:37i9dQZF1DXcBWIGoYBM5M"
assert rw("https://open.spotify.com/") == "-" and rw("https://open.spotify.com/genre/x") == "-"
assert rw("https://open.spotify.com/track/a b") == "-"
assert (
    rw("https://store.steampowered.com/app/620/Portal_2/")
    == "steam://openurl/https://store.steampowered.com/app/620/Portal_2/"
)
assert rw("https://steamcommunity.com/id/someone") == "steam://openurl/https://steamcommunity.com/id/someone"
assert rw("https://store.epicgames.com/en-US/p/fortnite") == "com.epicgames.launcher://store/p/fortnite"
assert rw("https://store.epicgames.com/p/rocket-league?x=1") == "com.epicgames.launcher://store/p/rocket-league"
assert rw("https://store.epicgames.com/en-US/free-games") == "-"
assert rw("https://tidal.com/browse/track/12345") == "tidal://track/12345"
assert rw("https://listen.tidal.com/album/678") == "tidal://album/678"
assert rw("https://music.apple.com/us/album/x/123?i=4") == "itunes://music.apple.com/us/album/x/123?i=4"
for trick in (
    "https://store.steampowered.com:x@evil.example/",
    "https://store.steampowered.com@evil.example/",
    "https://music.apple.com:443@evil.example/a",
    "https://evil.example\\\\@store.steampowered.com/",
    'https://steamcommunity.com/id/a" -applaunch 1',
    "https://steamcommunity.com/id/a b",
    "https://steamcommunity.com/id/\u0430",
):
    assert rw(trick) == "-", trick
assert (
    rw("https://example.com/track/1") == "-"
    and rw("spotify:track:1") == "-"
    and rw("https://open.spotify.com.evil.test/track/1") == "-"
)
# each switch: everything but Spotify, then only Spotify
assert (
    rw("https://open.spotify.com/track/1", 31 & ~1) == "-"
    and rw("https://tidal.com/track/1", 31 & ~1) == "tidal://track/1"
)
assert (
    rw("https://store.steampowered.com/app/1", 1) == "-"
    and rw("https://open.spotify.com/track/1", 1) == "spotify:track:1"
)
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    st = pathlib.Path(d) / "native-state.txt"
    assert run(code, "bool", str(st), "steam", "1").strip() == "1"  # no file: the default
    st.write_text(
        "%OpenInApp\tsteam\tbool\t0\tSteam\tdesc\t\n%OpenInApp\tspotify\tbool\t1\tSpotify\tdesc\t\n%Other\ttidal\tbool\t0\n"
    )
    assert run(code, "bool", str(st), "steam", "1").strip() == "0"
    assert run(code, "bool", str(st), "spotify", "0").strip() == "1"
    assert run(code, "bool", str(st), "tidal", "1").strip() == "1"
print("OpenInApp native ok" + (f" (the OS hand-off: {', '.join(checked)})" if checked else ""))
