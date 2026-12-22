# SPDX-License-Identifier: GPL-3.0-or-later
"""Find strings, functions and callers in the Linux Phoenix binary.

    python -I tools/re/phx.py str  "Log Out"            # where a string is, and code that loads it
    python -I tools/re/phx.py dis  0x10b73292 [count]    # disassemble from an address
    python -I tools/re/phx.py fn   0x10b73292            # disassemble the whole function around it
    python -I tools/re/phx.py callers 0x10b6be00         # direct calls to a function

Needs capstone and numpy (any venv). Addresses are virtual addresses as in
Phoenix's own image (where it is loaded, minus the load base).
The cross-reference index is cached in ~/.cache/oncord/.
"""

import mmap
import os
import struct
import sys

import numpy as np

EXE = (
    os.environ.get("PHX")
    or sorted(__import__("glob").glob(os.path.expanduser("~/.config/discord/phoenix-*/bin/discord-phoenix")))[-1]
)


class Image:
    def __init__(self, path=EXE):
        self.path = path
        self.f = open(path, "rb")
        self.m = mmap.mmap(self.f.fileno(), 0, access=mmap.ACCESS_READ)
        self.loads = []  # (vaddr, offset, filesz, flags)
        (phoff,) = struct.unpack_from("<Q", self.m, 0x20)
        phentsize, phnum = struct.unpack_from("<HH", self.m, 0x36)
        for i in range(phnum):
            t, fl, off, va, _pa, fsz, _msz, _al = struct.unpack_from("<IIQQQQQQ", self.m, phoff + i * phentsize)
            if t == 1:
                self.loads.append((va, off, fsz, fl))
        self.text = next(s for s in self.loads if s[3] & 1)
        self._lea = None
        self._calls = None

    # address <-> file offset
    def off(self, va):
        for v, o, n, _ in self.loads:
            if v <= va < v + n:
                return o + va - v
        return None

    def read(self, va, n):
        o = self.off(va)
        return None if o is None else self.m[o : o + n]

    def cstr(self, va, n=60):
        b = self.read(va, n) or b""
        return b.split(b"\0")[0]

    def find(self, needle: bytes):
        """Virtual addresses of every copy of needle in non-code segments."""
        out = []
        for v, o, n, fl in self.loads:
            if fl & 1:
                continue
            p = o
            while True:
                p = self.m.find(needle, p, o + n)
                if p < 0:
                    break
                out.append(v + p - o)
                p += 1
        return out

    # ---- cross references
    def _index(self, kind):
        v, o, n, _ = self.text
        cache = os.path.expanduser(
            f"~/.cache/oncord/{os.path.basename(os.path.dirname(os.path.dirname(self.path)))}-{kind}.npz"
        )
        if os.path.exists(cache):
            z = np.load(cache)
            return z["at"], z["to"]
        t = np.frombuffer(self.m, dtype=np.uint8, count=n, offset=o)
        if kind == "lea":
            # rex.w (48/4c) 8d modrm(rip) disp32
            rex = (t[:-7] == 0x48) | (t[:-7] == 0x4C)
            i = np.nonzero(rex & (t[1:-6] == 0x8D) & ((t[2:-5] & 0xC7) == 0x05))[0]
            disp = (
                t[i + 3].astype(np.int64)
                | (t[i + 4].astype(np.int64) << 8)
                | (t[i + 5].astype(np.int64) << 16)
                | (t[i + 6].astype(np.int64) << 24)
            )
            disp = np.where(disp >= 1 << 31, disp - (1 << 32), disp)
            at = i.astype(np.int64) + v
            to = at + 7 + disp
        elif kind == "gotcall":  # call/jmp qword ptr [rip+disp] through a GOT slot -> the function in it
            i = np.nonzero((t[:-6] == 0xFF) & ((t[1:-5] == 0x15) | (t[1:-5] == 0x25)))[0]
            disp = (
                t[i + 2].astype(np.int64)
                | (t[i + 3].astype(np.int64) << 8)
                | (t[i + 4].astype(np.int64) << 16)
                | (t[i + 5].astype(np.int64) << 24)
            )
            disp = np.where(disp >= 1 << 31, disp - (1 << 32), disp)
            at = i.astype(np.int64) + v
            slot = at + 6 + disp
            got = self.got()
            keys = np.array(sorted(got), dtype=np.int64)
            vals = np.array([got[k] for k in keys.tolist()], dtype=np.int64)
            j = np.searchsorted(keys, slot)
            j = np.clip(j, 0, len(keys) - 1)
            ok = keys[j] == slot
            at, to = at[ok], vals[j[ok]]
        else:  # direct calls e8 rel32 landing inside the code
            i = np.nonzero(t[:-5] == 0xE8)[0]
            disp = (
                t[i + 1].astype(np.int64)
                | (t[i + 2].astype(np.int64) << 8)
                | (t[i + 3].astype(np.int64) << 16)
                | (t[i + 4].astype(np.int64) << 24)
            )
            disp = np.where(disp >= 1 << 31, disp - (1 << 32), disp)
            at = i.astype(np.int64) + v
            to = at + 5 + disp
            keep = (to >= v) & (to < v + n)
            at, to = at[keep], to[keep]
        order = np.argsort(to, kind="stable")
        at, to = at[order], to[order]
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        np.savez(cache, at=at, to=to)
        return at, to

    def refs(self, target, kind="lea"):
        """Code addresses that lea (or call) exactly target."""
        if kind == "any":
            return sorted(set(self.refs(target, "call")) | set(self.refs(target, "gotcall")))
        if kind == "gotcall":
            if getattr(self, "_gotcalls", None) is None:
                self._gotcalls = self._index("gotcall")
            at, to = self._gotcalls
        elif kind == "lea":
            if self._lea is None:
                self._lea = self._index("lea")
            at, to = self._lea
        else:
            if self._calls is None:
                self._calls = self._index("call")
            at, to = self._calls
        a = np.searchsorted(to, target)
        b = np.searchsorted(to, target, side="right")
        return sorted(int(x) for x in at[a:b])

    # ---- disassembly
    def dis(self, va, count=40, stop_at_ret=False):
        import capstone

        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        md.detail = False
        code = self.read(va, count * 15)
        out = []
        for ins in md.disasm(code, va):
            note = ""
            if "rip" in ins.op_str and "[" in ins.op_str:
                try:
                    d = int(ins.op_str.split("rip")[1].split("]")[0].replace(" ", ""), 16)
                    tgt = ins.address + ins.size + d
                    s = self.cstr(tgt, 40)
                    note = f"  ; {tgt:#x} {s[:40]!r}" if s and all(32 <= c < 127 for c in s[:8]) else f"  ; {tgt:#x}"
                except ValueError:
                    pass
            if ins.bytes[:2] == b"\xff\x15":
                fn = self.got().get(ins.address + 6 + struct.unpack_from("<i", ins.bytes, 2)[0])
                if fn:
                    note = f"  ; -> {fn:#x}"
            out.append((ins.address, ins.size, f"{ins.mnemonic} {ins.op_str}{note}", ins.bytes))
            if len(out) >= count or (stop_at_ret and ins.mnemonic in ("ret", "ud2")):
                break
        return out

    def _funcs(self):
        """Every function start, from .eh_frame_hdr's sorted lookup table."""
        if getattr(self, "_fstarts", None) is None:
            sec = self.section(".eh_frame_hdr")
            va, o = sec[1], sec[2]
            ver, ptr_enc, cnt_enc, tab_enc = self.m[o : o + 4]
            assert (ver, cnt_enc, tab_enc) == (1, 0x03, 0x3B), "unexpected eh_frame_hdr encoding"
            (n,) = struct.unpack_from("<I", self.m, o + 8)
            t = np.frombuffer(self.m, dtype="<i4", count=2 * n, offset=o + 12).reshape(-1, 2)
            self._fstarts = t[:, 0].astype(np.int64) + va
        return self._fstarts

    def func_start(self, va):
        f = self._funcs()
        i = np.searchsorted(f, va, side="right") - 1
        return int(f[i]) if i >= 0 else None

    def func_end(self, va):
        f = self._funcs()
        i = np.searchsorted(f, va, side="right")
        return int(f[i]) if i < len(f) else None

    def section(self, name):
        if getattr(self, "_secs", None) is None:
            self._secs = {}
            (shoff,) = struct.unpack_from("<Q", self.m, 0x28)
            shentsize, shnum, shstrndx = struct.unpack_from("<HHH", self.m, 0x3A)

            def sh(i):
                return struct.unpack_from("<IIQQQQ", self.m, shoff + i * shentsize)

            st = sh(shstrndx)[4]
            for i in range(shnum):
                nm, _t, _f, a, off, size = sh(i)
                self._secs[self.m[st + nm : self.m.find(b"\0", st + nm)].decode()] = (nm, a, off, size)
        return self._secs[name]

    def got(self):
        """GOT slot address -> function it holds (from R_X86_64_RELATIVE relocations)."""
        if getattr(self, "_got", None) is None:
            cache = os.path.expanduser(
                "~/.cache/oncord/" + os.path.basename(os.path.dirname(os.path.dirname(self.path))) + "-got.npz"
            )
            if os.path.exists(cache):
                z = np.load(cache)
                slot, fn = z["slot"], z["fn"]
            else:
                _n, _a, off, size = self.section(".rela.dyn")
                r = np.frombuffer(self.m, dtype="<u8", count=size // 8, offset=off).reshape(-1, 3)
                _n, ga, _o, gsz = self.section(".got")
                keep = (r[:, 1] == 8) & (r[:, 0] >= ga) & (r[:, 0] < ga + gsz)
                slot, fn = r[keep, 0].astype(np.int64), r[keep, 2].astype(np.int64)
                np.savez(cache, slot=slot, fn=fn)
            self._got = dict(zip(slot.tolist(), fn.tolist(), strict=False))
        return self._got

    def calls_in(self, start, end=None):
        """(site, callee) for every direct or GOT call in [start, end)."""
        import capstone

        end = end or self.func_end(start)
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        got = self.got()
        out = []
        for ins in md.disasm(self.read(start, end - start), start):
            if ins.mnemonic != "call":
                continue
            b = ins.bytes
            if b[0] == 0xE8:
                out.append((ins.address, int(ins.op_str, 16)))
            elif b[:2] == b"\xff\x15":
                slot = ins.address + 6 + struct.unpack_from("<i", b, 2)[0]
                out.append((ins.address, got.get(slot, -slot)))
        return out


def main(argv):
    img = Image()
    cmd = argv[1]
    if cmd == "str":
        for a in img.find(argv[2].encode()):
            print(f"{a:#x} {img.cstr(a, 80)!r}")
            for r in img.refs(a)[:20]:
                print(f"    lea at {r:#x}  (fn ~{(img.func_start(r) or 0):#x})")
    elif cmd == "dis":
        for a, _n, t, _b in img.dis(int(argv[2], 16), int(argv[3]) if len(argv) > 3 else 40):
            print(f"{a:#x}: {t}")
    elif cmd == "fn":
        s = img.func_start(int(argv[2], 16))
        e = img.func_end(s)
        print(f"function {s:#x}..{e:#x} ({e - s} bytes)")
        for a, _n, t, _b in img.dis(s, 100000):
            if a >= e:
                break
            print(f"{a:#x}: {t}")
    elif cmd == "calls":
        s = img.func_start(int(argv[2], 16))
        for site, c in img.calls_in(s):
            print(f"{site:#x} -> {c:#x}")
    elif cmd == "callers":
        for r in img.refs(int(argv[2], 16), "any"):
            print(f"{r:#x}  (fn ~{(img.func_start(r) or 0):#x})")


if __name__ == "__main__":
    main(sys.argv)
