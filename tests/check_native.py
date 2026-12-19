import glob, mmap, os, re, struct, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = (ROOT / "preload" / "oncord_native.c").read_text()
MAC_SRC = (ROOT / "macos" / "native_builds.h").read_text()
ENTRY = r"\[(\w+)\]\s*=\s*\{(0x[0-9a-f]+),\s*(0x[0-9a-f]+),\s*(0x[0-9a-f]+)\}"
# {"version", { [NAME] = {addr, len, fnv}, ... }, ...}
def builds(src):
    return [(v, re.findall(ENTRY, body)) for v, body in
            re.findall(r'\{"([\d.]+)", \{(.*?)\n    \}', src, re.S)]


BUILDS = builds(SRC)
MAC_BUILDS = builds(MAC_SRC)
# arm64: the first 4 instructions of each hooked function, and the page title site
MAC_STARTS = {name: [int(w, 16) for w in re.findall(r"W\((0x[0-9a-f]+)\)", body)] for name, body in
              re.findall(r"static const uint8_t (\w+)_START\[16\] = \{.*?\n(.*?)\};", MAC_SRC, re.S)}
MAC_STARTS["SIDEBAR_ROW"] = MAC_STARTS.pop("ROW")
MAC_STARTS["NAME_RENDER"] = MAC_STARTS.pop("NAME")
MAC_SITES = dict(re.findall(r'\{"([\d.]+)", \{(0x[0-9a-f]+, 0x[0-9a-f]+, 0x[0-9a-f]+)\}\}', MAC_SRC))
CORE = re.findall(r"^\s*(\w+),", re.search(r"enum \{(.*?)NFN,", SRC, re.S).group(1), re.M)
VIEWS = re.findall(r"^\s*(\w+),", re.search(r"enum \{.*?\n\s*(PHX_RENDER,.*?)NVIEW", SRC, re.S).group(1), re.M)
# the test aid (install_showcase): ONCORD_NATIVE_SHOWCASE draws a page in the sign-in form's place
SHOWCASE = re.findall(r"^\s*(\w+)(?: = NVIEW)?,", re.search(r"enum \{.*?\n\s*NVIEW,(.*?)NALL", SRC, re.S).group(1), re.M)
MENU = {"SIDEBAR_ROW", "SIDEBAR_LOGOUT", "VEC_GROW"}
FEATURES = {
    "native page + oncord category": [set(CORE) | MENU,
                                      set(VIEWS) | {"TRANSLATE", "RUST_ALLOC", "PAGE_SELECTED", "THEME"} | MENU],
    "device icons (PlatformIndicators)": [{"NAME_RENDER", "NAME_VIEW", "ICON_RENDER", "THEME", "DIV_NEW",
                                           "DIV_FLEX", "CHILDREN_PUSH", "DIV_INTO_ANY"}],
    "showcase (test aid)": [set(SHOWCASE)],
}


def fnv1a(b):
    h = 0xcbf29ce484222325
    for x in b:
        h = ((h ^ x) * 0x100000001b3) & 0xFFFFFFFFFFFFFFFF
    return h


def elf_loads(m):
    phoff, = struct.unpack_from("<Q", m, 0x20)
    phentsize, phnum = struct.unpack_from("<HH", m, 0x36)
    loads = []
    for i in range(phnum):
        t, _fl, off, va, _pa, fsz, _msz, _al = struct.unpack_from("<IIQQQQQQ", m, phoff + i * phentsize)
        if t == 1:
            loads.append((va, off, fsz))
    return loads


def macho_loads(m):
    """The arm64 program's segments (of a universal file: its arm64 slice)."""
    start = 0
    if m[:4] == b"\xca\xfe\xba\xbe":
        n, = struct.unpack_from(">I", m, 4)
        slices = [struct.unpack_from(">IIII", m, 8 + 20 * i) for i in range(n)]
        start = next(off for cpu, _sub, off, _sz in slices if cpu == 0x0100000C)
    ncmds, = struct.unpack_from("<I", m, start + 16)
    off, loads = start + 32, []
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", m, off)
        if cmd == 0x19:   # LC_SEGMENT_64
            va, _vs, fo, fs = struct.unpack_from("<QQQQ", m, off + 24)
            loads.append((va, start + fo, fs))
        off += size
    return loads


def main(exe):
    print(exe)
    with open(exe, "rb") as f:
        m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        mac = m[:4] in (b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe")
        loads = macho_loads(m) if mac else elf_loads(m)

        def read(va, n):
            for v, o, sz in loads:
                if v <= va and va + n <= v + sz:
                    return m[o + va - v:o + va - v + n]
            return b""

        fits = None
        for version, table in (MAC_BUILDS if mac else BUILDS):
            good = {name: fnv1a(read(int(addr, 16), int(length, 16))) == int(want, 16)
                    for name, addr, length, want in table}
            if all(good.values()):
                fits = version
                print(f"Phoenix {version}:")
                for name, addr, _l, _w in table:
                    print(f"ok  {name:20} {addr}")
                if mac and not mac_extras(version, table, read):
                    return 1
                break
            print(f"not {version} ({sum(good.values())}/{len(good)} functions fit)")
    if fits is None:
        print("no build oncord knows: native features stay off (Phoenix runs as normal)")
        return 1
    have = {name for name, *_ in table}
    for feature, ways in FEATURES.items():
        print(f"{feature}: {'on' if any(need <= have for need in ways) else 'not ported to this build'}")
    return 0


def mac_extras(version, table, read):
    """What native_mac.c checks besides the fingerprints."""
    addr = {name: int(a, 16) for name, a, *_ in table}
    ok = True
    for name, words in MAC_STARTS.items():
        if name in addr:
            good = read(addr[name], 16) == struct.pack("<4I", *words)
            ok &= good
            print(f"{'ok ' if good else 'BAD'} {name:20} starts as the hook expects")
    site = [int(x, 16) for x in MAC_SITES.get(version, "0, 0, 0").split(", ")]
    good = site[0] and fnv1a(read(site[0], site[1])) == site[2]
    ok &= bool(good)
    print(f"{'ok ' if good else 'BAD'} {'page title site':20} {hex(site[0])}")
    return ok


if __name__ == "__main__":
    exe = sys.argv[1] if len(sys.argv) > 1 else sorted(
        glob.glob(os.path.expanduser("~/.config/discord/phoenix-*/bin/discord-phoenix")))[-1]
    sys.exit(main(exe))
