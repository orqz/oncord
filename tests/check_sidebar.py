import glob
import mmap
import re
import struct
import sys
from pathlib import Path

LABELS = [
    ("Phoenix", True, "PHOENIX", "System"),
]


def segments(m):
    phoff, = struct.unpack_from("<Q", m, 0x20)
    phentsize, phnum = struct.unpack_from("<HH", m, 0x36)
    out = []
    for i in range(phnum):
        p_type, p_flags, p_off, p_vaddr, _pa, p_filesz = struct.unpack_from("<IIQQQQ", m, phoff + i * phentsize)
        if p_type == 1:
            out.append((p_off, p_vaddr, p_filesz, p_flags))
    return out


def sections(m):
    shoff, = struct.unpack_from("<Q", m, 0x28)
    shentsize, shnum, shstrndx = struct.unpack_from("<HHH", m, 0x3a)
    def sh(i):
        return struct.unpack_from("<IIQQQQ", m, shoff + i * shentsize)
    strtab = sh(shstrndx)[4]
    out = []
    for i in range(shnum):
        name, _t, _f, _a, off, size = sh(i)
        end = m.find(b"\0", strtab + name)
        out.append((m[strtab + name:end].decode(), off, size))
    return out


def main(path):
    f = open(path, "rb")
    m = mmap.mmap(f.fileno(), 0, prot=mmap.PROT_READ)
    segs = segments(m)
    ro = next(s for s in segs if not s[3] & 3)
    tx = next(s for s in segs if s[3] & 1)

    def ro_bytes(va, n):
        if not (ro[1] <= va and va + n <= ro[1] + ro[2]):
            return b""
        o = va - ro[1] + ro[0]
        return m[o:o + n]

    text = m[tx[0]:tx[0] + tx[2]]

    def target(i):
        return tx[1] + i + 7 + struct.unpack_from("<i", text, i + 3)[0]

    def points_to(i, s):
        b = s.encode()
        return ro_bytes(target(i), len(b)) == b

    found = [[] for _ in LABELS]
    for mt in re.finditer(rb"\x48\x8d\x05", text):
        i = mt.start()
        first = ro_bytes(target(i), 1)
        for n, (fb, exact, key, nxt) in enumerate(LABELS):
            if first != fb[:1].encode() or not points_to(i, fb):
                continue
            w = text[i:i + 0xa0]
            ln = w.find(b"\x49\xc7\x40\x08", 7)
            if ln < 0:
                continue
            k = -1
            for j in range(ln, 0xa0 - 7):
                if w[j:j + 3] == b"\x48\x8d\x05":
                    break
                if w[j:j + 3] == b"\x48\x8d\x35" and points_to(i + j, key) \
                        and ro_bytes(target(i + j) + len(key), 1) != b"_":
                    k = j
                    break
            h = w.find(b"\x48\xb9", k + 1) if k >= 0 else -1
            if k < 0 or h < 0 or h > k + 0x20:
                continue
            length = struct.unpack_from("<I", w, ln + 4)[0]
            if (length != len(fb.encode())) if exact else (length < len(fb.encode())):
                continue
            if nxt:
                start = i + h + 8
                if not any(text[q] in (0x48, 0x4c) and text[q + 1] == 0x8d and text[q + 2] & 0xc7 == 5
                           and points_to(q, nxt) for q in range(start, start + 0x88)):
                    continue
            found[n].append(hex(tx[1] + i))
    ok = True
    for (fb, _e, key, nxt), sites in zip(LABELS, found):
        good = len(sites) == 1
        ok &= good
        print("{} {:42} {:24} {}".format("ok " if good else "BAD", fb[:40], key, sites))
    print("sidebar patch fits this Phoenix" if ok else "sidebar patch would be skipped (Phoenix stays unpatched)")
    return 0 if ok else 1


if __name__ == "__main__":
    exe = sys.argv[1] if len(sys.argv) > 1 else sorted(
        glob.glob(str(Path.home() / ".config/discord/phoenix-*/bin/discord-phoenix")))[-1]
    print(exe)
    sys.exit(main(exe))
