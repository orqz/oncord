# SPDX-License-Identifier: GPL-3.0-or-later
"""phx.py for the macOS Phoenix (Mach-O, arm64 or x86_64).

    PHX=.../Discord.app/Contents/MacOS/Discord python -I tools/re/macho.py str "us-logout"
    ... macho.py fn 0x1000abcd           # disassemble the whole function around it
    ... macho.py calls 0x1000abcd        # bl/call targets in a function
    ... macho.py callers 0x1000abcd      # direct calls to a function
    ... macho.py refs 0x11a000000        # code that computes this address (adrp+add/ldr, lea)

Function bounds come from LC_FUNCTION_STARTS. Addresses are the image's own
(the __TEXT segment starts at 0x100000000). Needs capstone and numpy.
The index is cached in ~/.cache/oncord/.
"""

import hashlib
import mmap
import os
import struct
import sys

import numpy as np

EXE = os.environ.get("PHX", "")


def uleb(b, p):
    r = s = 0
    while True:
        x = b[p]
        p += 1
        r |= (x & 0x7F) << s
        s += 7
        if x < 0x80:
            return r, p


class MachO:
    def __init__(self, path=EXE):
        self.path = path
        self.f = open(path, "rb")
        self.m = mmap.mmap(self.f.fileno(), 0, access=mmap.ACCESS_READ)
        magic, cpu, _sub, _ft, ncmds, _sz, _fl, _r = struct.unpack_from("<IiiIIIII", self.m, 0)
        assert magic == 0xFEEDFACF, "expected a single-architecture 64-bit Mach-O file"
        self.arm = cpu == 0x0100000C
        self.segs, self.secs = [], {}
        p = 32
        fstarts = None
        for _ in range(ncmds):
            cmd, size = struct.unpack_from("<II", self.m, p)
            if cmd == 0x19:  # LC_SEGMENT_64
                name = self.m[p + 8 : p + 24].rstrip(b"\0").decode()
                va, vs, fo, fs, _mx, ip, ns, _f = struct.unpack_from("<QQQQiiII", self.m, p + 24)
                self.segs.append((name, va, vs, fo, fs, ip))
                q = p + 72
                for _ in range(ns):
                    sn = self.m[q : q + 16].rstrip(b"\0").decode()
                    a, s, o = struct.unpack_from("<QQI", self.m, q + 32)
                    self.secs[(name, sn)] = (a, s, o)
                    q += 80
            elif cmd == 0x26:  # LC_FUNCTION_STARTS
                fstarts = struct.unpack_from("<II", self.m, p + 8)
            p += size
        self.text = self.secs[("__TEXT", "__text")]
        self.base = next(s[1] for s in self.segs if s[0] == "__TEXT")
        o, n = fstarts
        b = self.m[o : o + n]
        addr, q, out = self.base, 0, []
        while q < n:
            d, q = uleb(b, q)
            if d == 0:
                break
            addr += d
            out.append(addr)
        self._fstarts = np.array(out, dtype=np.int64)
        self.key = hashlib.sha1(self.m[:4096] + self.m[-4096:]).hexdigest()[:12]

    def off(self, va):
        for _n, v, _vs, fo, fs, _p in self.segs:
            if v <= va < v + fs:
                return fo + va - v
        return None

    def read(self, va, n):
        o = self.off(va)
        return None if o is None else self.m[o : o + n]

    def u64(self, va):
        return struct.unpack("<Q", self.read(va, 8))[0]

    def cstr(self, va, n=80):
        return (self.read(va, n) or b"").split(b"\0")[0]

    def find(self, needle: bytes):
        out = []
        for name, v, _vs, fo, fs, _p in self.segs:
            if name in ("__PAGEZERO", "__LINKEDIT"):
                continue
            p = fo
            while True:
                p = self.m.find(needle, p, fo + fs)
                if p < 0:
                    break
                out.append(v + p - fo)
                p += 1
        return out

    # ---- functions
    def func_start(self, va):
        f = self._fstarts
        i = np.searchsorted(f, va, side="right") - 1
        return int(f[i]) if i >= 0 else None

    def func_end(self, va):
        f = self._fstarts
        i = np.searchsorted(f, va, side="right")
        return int(f[i]) if i < len(f) else self.text[0] + self.text[1]

    # ---- index: (at, to) sorted by to
    def _index(self, kind):
        cache = os.path.expanduser(f"~/.cache/oncord/macho-{self.key}-{kind}.npz")
        if os.path.exists(cache):
            z = np.load(cache)
            return z["at"], z["to"]
        va, size, off = self.text
        if self.arm:
            w = np.frombuffer(self.m, dtype="<u4", count=size // 4, offset=off).astype(np.int64)
            pc = va + 4 * np.arange(len(w), dtype=np.int64)
            if kind == "call":
                i = np.nonzero((w & 0xFC000000) == 0x94000000)[0]
                imm = w[i] & 0x3FFFFFF
                imm = np.where(imm >= 1 << 25, imm - (1 << 26), imm)
                at, to = pc[i], pc[i] + imm * 4
            else:  # adrp then add/ldr/str on the same register, up to 8 instructions later
                isadrp = (w & 0x9F000000) == 0x90000000
                rd = w & 31
                immlo = (w >> 29) & 3
                immhi = (w >> 5) & 0x7FFFF
                imm = (immhi << 2) | immlo
                imm = np.where(imm >= 1 << 20, imm - (1 << 21), imm)
                page = (pc & ~0xFFF) + (imm << 12)
                isadd = (w & 0xFF800000) == 0x91000000  # add x, x, #imm12 (shift 0)
                isldr = (w & 0xFFC00000) == 0xF9400000  # ldr x, [x, #imm*8]
                isldrw = (w & 0xFFC00000) == 0xB9400000  # ldr w
                isldrq = (w & 0xFFC00000) == 0x3DC00000  # ldr q
                rn = (w >> 5) & 31
                imm12 = (w >> 10) & 0xFFF
                lo = np.where(isadd, imm12, np.where(isldr, imm12 * 8, np.where(isldrw, imm12 * 4, imm12 * 16)))
                use = isadd | isldr | isldrw | isldrq
                ats, tos = [], []
                for k in range(1, 9):
                    j = np.nonzero(use[k:] & isadrp[:-k] & (rn[k:] == rd[:-k]))[0]
                    ats.append(pc[j + k])
                    tos.append(page[j] + lo[j + k])
                at, to = np.concatenate(ats), np.concatenate(tos)
        else:
            t = np.frombuffer(self.m, dtype=np.uint8, count=size, offset=off)
            if kind == "call":
                i = np.nonzero(t[:-5] == 0xE8)[0]
                d = (
                    t[i + 1].astype(np.int64)
                    | (t[i + 2].astype(np.int64) << 8)
                    | (t[i + 3].astype(np.int64) << 16)
                    | (t[i + 4].astype(np.int64) << 24)
                )
                d = np.where(d >= 1 << 31, d - (1 << 32), d)
                at = i.astype(np.int64) + va
                to = at + 5 + d
            else:
                rex = (t[:-7] == 0x48) | (t[:-7] == 0x4C)
                i = np.nonzero(rex & ((t[1:-6] == 0x8D) | (t[1:-6] == 0x8B)) & ((t[2:-5] & 0xC7) == 0x05))[0]
                d = (
                    t[i + 3].astype(np.int64)
                    | (t[i + 4].astype(np.int64) << 8)
                    | (t[i + 5].astype(np.int64) << 16)
                    | (t[i + 6].astype(np.int64) << 24)
                )
                d = np.where(d >= 1 << 31, d - (1 << 32), d)
                at = i.astype(np.int64) + va
                to = at + 7 + d
        keep = to >= self.base
        at, to = at[keep], to[keep]
        o = np.argsort(to, kind="stable")
        at, to = at[o], to[o]
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        np.savez(cache, at=at, to=to)
        return at, to

    def refs(self, target, kind="ref"):
        attr = "_ix_" + kind
        if getattr(self, attr, None) is None:
            setattr(self, attr, self._index(kind))
        at, to = getattr(self, attr)
        a = np.searchsorted(to, target)
        b = np.searchsorted(to, target, side="right")
        return sorted(int(x) for x in at[a:b])

    def refs_range(self, lo, hi, kind="ref"):
        attr = "_ix_" + kind
        if getattr(self, attr, None) is None:
            setattr(self, attr, self._index(kind))
        at, to = getattr(self, attr)
        a = np.searchsorted(to, lo)
        b = np.searchsorted(to, hi)
        return [(int(x), int(y)) for x, y in zip(at[a:b], to[a:b], strict=False)]

    # ---- disassembly
    def md(self):
        import capstone

        if self.arm:
            return capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
        return capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)

    def dis(self, va, end):
        md = self.md()
        code = self.read(va, end - va)
        out = []
        pages = {}
        for ins in md.disasm(code, va):
            note = ""
            if self.arm:
                w = struct.unpack("<I", ins.bytes)[0]
                if ins.mnemonic == "adrp":
                    pages[w & 31] = int(ins.op_str.split("#")[1], 16)
                elif ins.mnemonic in ("add", "ldr") and "#" in ins.op_str:
                    rn = (w >> 5) & 31
                    if rn in pages:
                        imm12 = (w >> 10) & 0xFFF
                        lo = imm12 if ins.mnemonic == "add" else imm12 * (8 if (w >> 30) == 3 else 4)
                        tgt = pages[rn] + lo
                        s = self.cstr(tgt, 48)
                        note = (
                            f"  ; {tgt:#x} {s!r}"
                            if len(s) >= 3 and all(32 <= c < 127 for c in s[:8])
                            else f"  ; {tgt:#x}"
                        )
            out.append((ins.address, f"{ins.mnemonic} {ins.op_str}{note}"))
        return out

    def calls_in(self, start, end=None):
        end = end or self.func_end(start)
        out = []
        if self.arm:
            for a, t in self.dis(start, end):
                if t.startswith("bl #"):
                    out.append((a, int(t[4:].split()[0], 16)))
        else:
            for a, t in self.dis(start, end):
                if t.startswith("call 0x"):
                    out.append((a, int(t[5:].split()[0], 16)))
        return out


def main(argv):
    img = MachO()
    cmd = argv[1]
    if cmd == "str":
        for a in img.find(argv[2].encode()):
            print(f"{a:#x} {img.cstr(a, 80)!r}")
            for r in img.refs(a)[:30]:
                print(f"    ref at {r:#x}  (fn {(img.func_start(r) or 0):#x})")
    elif cmd == "refs":
        for r in img.refs(int(argv[2], 16)):
            print(f"{r:#x}  (fn {(img.func_start(r) or 0):#x})")
    elif cmd == "fn":
        s = img.func_start(int(argv[2], 16))
        e = img.func_end(s)
        print(f"function {s:#x}..{e:#x} ({e - s} bytes)")
        for a, t in img.dis(s, e):
            print(f"{a:#x}: {t}")
    elif cmd == "dis":
        a0 = int(argv[2], 16)
        for a, t in img.dis(a0, a0 + 4 * int(argv[3] if len(argv) > 3 else 40)):
            print(f"{a:#x}: {t}")
    elif cmd == "calls":
        s = img.func_start(int(argv[2], 16))
        for site, c in img.calls_in(s):
            print(f"{site:#x} -> {c:#x}")
    elif cmd == "callers":
        for r in img.refs(int(argv[2], 16), "call"):
            print(f"{r:#x}  (fn {(img.func_start(r) or 0):#x})")


if __name__ == "__main__":
    main(sys.argv)
