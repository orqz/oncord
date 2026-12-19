import glob, mmap, os, re, struct, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = (ROOT / "preload" / "oncord_native.c").read_text()
ENTRY = r"\[(\w+)\]\s*=\s*\{(0x[0-9a-f]+),\s*(0x[0-9a-f]+),\s*(0x[0-9a-f]+)\}"
# {"version", { [NAME] = {addr, len, fnv}, ... }, ...}
BUILDS = [(v, re.findall(ENTRY, body)) for v, body in
          re.findall(r'\{"([\d.]+)", \{(.*?)\n    \}', SRC, re.S)]
CORE = re.findall(r"^\s*(\w+),", re.search(r"enum \{(.*?)NFN,", SRC, re.S).group(1), re.M)
VIEWS = re.findall(r"^\s*(\w+),", re.search(r"enum \{.*?\n\s*(PHX_RENDER,.*?)NALL", SRC, re.S).group(1), re.M)
MENU = {"SIDEBAR_ROW", "SIDEBAR_LOGOUT", "VEC_GROW"}
FEATURES = {
    "native page + oncord category": [set(CORE) | MENU,
                                      set(VIEWS) | {"TRANSLATE", "RUST_ALLOC", "PAGE_SELECTED", "THEME"} | MENU],
    "device icons (PlatformIndicators)": [{"NAME_RENDER", "NAME_VIEW", "ICON_RENDER", "THEME", "DIV_NEW",
                                           "DIV_FLEX", "CHILDREN_PUSH", "DIV_INTO_ANY"}],
}


def fnv1a(b):
    h = 0xcbf29ce484222325
    for x in b:
        h = ((h ^ x) * 0x100000001b3) & 0xFFFFFFFFFFFFFFFF
    return h


def main(exe):
    print(exe)
    with open(exe, "rb") as f:
        m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        phoff, = struct.unpack_from("<Q", m, 0x20)
        phentsize, phnum = struct.unpack_from("<HH", m, 0x36)
        loads = []
        for i in range(phnum):
            t, _fl, off, va, _pa, fsz, _msz, _al = struct.unpack_from("<IIQQQQQQ", m, phoff + i * phentsize)
            if t == 1:
                loads.append((va, off, fsz))

        def read(va, n):
            for v, o, sz in loads:
                if v <= va and va + n <= v + sz:
                    return m[o + va - v:o + va - v + n]
            return b""

        fits = None
        for version, table in BUILDS:
            good = {name: fnv1a(read(int(addr, 16), int(length, 16))) == int(want, 16)
                    for name, addr, length, want in table}
            if all(good.values()):
                fits = version
                print(f"Phoenix {version}:")
                for name, addr, _l, _w in table:
                    print(f"ok  {name:20} {addr}")
                break
            print(f"not {version} ({sum(good.values())}/{len(good)} functions fit)")
    if fits is None:
        print("no build oncord knows: native features stay off (Phoenix runs as normal)")
        return 1
    have = {name for name, *_ in table}
    for feature, ways in FEATURES.items():
        print(f"{feature}: {'on' if any(need <= have for need in ways) else 'not ported to this build'}")
    return 0


if __name__ == "__main__":
    exe = sys.argv[1] if len(sys.argv) > 1 else sorted(
        glob.glob(os.path.expanduser("~/.config/discord/phoenix-*/bin/discord-phoenix")))[-1]
    sys.exit(main(exe))
