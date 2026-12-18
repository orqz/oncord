import glob, mmap, os, re, struct, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = (ROOT / "preload" / "oncord_native.c").read_text()
TABLE = re.findall(r"\[(\w+)\]\s*=\s*\{(0x[0-9a-f]+),\s*(0x[0-9a-f]+),\s*(0x[0-9a-f]+)\}", SRC)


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

        ok = True
        for name, addr, length, want in TABLE:
            good = fnv1a(read(int(addr, 16), int(length, 16))) == int(want, 16)
            ok &= good
            print(f"{'ok ' if good else 'BAD'} {name:16} {addr}")
    print("native page fits this Phoenix" if ok else "native page would stay off (Phoenix runs as normal)")
    return 0 if ok and TABLE else 1


if __name__ == "__main__":
    exe = sys.argv[1] if len(sys.argv) > 1 else sorted(
        glob.glob(os.path.expanduser("~/.config/discord/phoenix-*/bin/discord-phoenix")))[-1]
    sys.exit(main(exe))
