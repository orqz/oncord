# SPDX-License-Identifier: GPL-3.0-or-later
"""Table entries for a native plugin (plugins/<plugin>/native.addr.h), read
from a Phoenix binary: Linux ELF (discord-phoenix), Windows PE (Discord.exe)
or macOS arm64 Mach-O (Discord.app/Contents/MacOS/Discord).

    python -I tools/re/native_fn.py BINARY fn ADDR [LEN]   # {addr, len, fnv} + START(...) for a hook
    python -I tools/re/native_fn.py BINARY whole ADDR      # {addr, len, fnv} over the whole function
    python -I tools/re/native_fn.py BINARY bytes ADDR N    # N bytes as FROM(...), for a patch
    python -I tools/re/native_fn.py BINARY dis ADDR [N]    # N instructions from ADDR

Addresses as the tables use them: ELF and Mach-O virtual addresses (Mach-O's
__TEXT starts at 0x100000000), PE RVAs (Discord.exe's own, no image base).
LEN defaults to 0x40 ("its start only", as most entries are). START is how
many bytes hook() moves: x86-64 at least 14 whole instructions with nothing
rip-relative (pass --start N to choose N), arm64 exactly 16 (4 instructions).

Function bounds (whole): ELF .eh_frame_hdr, PE .pdata, Mach-O
LC_FUNCTION_STARTS. Needs capstone (and numpy for ELF/Mach-O bounds).
"""

import mmap
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def fnv1a(b):
    h = 0xCBF29CE484222325
    for x in b:
        h = ((h ^ x) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


class Binary:
    def __init__(self, path):
        self.path = path
        self.f = open(path, "rb")
        self.m = mmap.mmap(self.f.fileno(), 0, access=mmap.ACCESS_READ)
        head = self.m[:4]
        self.segs = []  # (vaddr, file offset, size)
        self.arm = False
        if head == b"\x7fELF":
            self.kind = "elf"
            (phoff,) = struct.unpack_from("<Q", self.m, 0x20)
            phentsize, phnum = struct.unpack_from("<HH", self.m, 0x36)
            for i in range(phnum):
                t, _fl, off, va, _pa, fsz, _msz, _al = struct.unpack_from("<IIQQQQQQ", self.m, phoff + i * phentsize)
                if t == 1:
                    self.segs.append((va, off, fsz))
        elif head[:2] == b"MZ":
            self.kind = "pe"
            (nt,) = struct.unpack_from("<I", self.m, 0x3C)
            (nsec,) = struct.unpack_from("<H", self.m, nt + 6)
            (optsz,) = struct.unpack_from("<H", self.m, nt + 20)
            sec = nt + 24 + optsz
            self.pdata = None
            for i in range(nsec):
                name = self.m[sec + 40 * i : sec + 40 * i + 8].rstrip(b"\0")
                vsz, va, rsz, raw = struct.unpack_from("<IIII", self.m, sec + 40 * i + 8)
                self.segs.append((va, raw, min(vsz, rsz)))
                if name == b".pdata":
                    self.pdata = (raw, rsz)
        elif head == b"\xcf\xfa\xed\xfe":
            self.kind = "macho"
            _magic, cpu, _s, _ft, ncmds, _sz, _fl, _r = struct.unpack_from("<IiiIIIII", self.m, 0)
            self.arm = cpu == 0x0100000C
            p = 32
            for _ in range(ncmds):
                cmd, size = struct.unpack_from("<II", self.m, p)
                if cmd == 0x19:
                    va, _vs, fo, fs = struct.unpack_from("<QQQQ", self.m, p + 24)
                    if fs:
                        self.segs.append((va, fo, fs))
                p += size
        else:
            sys.exit("not an ELF, PE or thin Mach-O file (a universal Mac file: extract its arm64 slice)")

    def read(self, va, n):
        for v, o, sz in self.segs:
            if v <= va and va + n <= v + sz:
                return bytes(self.m[o + va - v : o + va - v + n])
        sys.exit(f"{va:#x}+{n:#x} isn't in the file")

    def bounds(self, va):
        if self.kind == "pe":
            raw, size = self.pdata
            best = None
            for k in range(0, size - 11, 12):
                s, e, _u = struct.unpack_from("<III", self.m, raw + k)
                if s <= va < e and (best is None or s > best[0]):
                    best = (s, e)
            if not best:
                sys.exit(f"{va:#x} is in no .pdata function")
            return best
        sys.path.insert(0, HERE)
        os.environ["PHX"] = self.path
        if self.kind == "elf":
            import phx

            img = phx.Image(self.path)
        else:
            import macho

            img = macho.MachO(self.path)
        return img.func_start(va), img.func_end(va)

    def dis(self, va, count):
        import capstone

        md = capstone.Cs(
            *(
                (capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
                if self.arm
                else (capstone.CS_ARCH_X86, capstone.CS_MODE_64)
            )
        )
        return list(md.disasm(self.read(va, count * 15 if not self.arm else count * 4), va))[:count]


def start_bytes(b, va, want):
    """The first instructions hook() moves, and what they are."""
    if b.arm:
        ins = b.dis(va, 4)
        words = ", ".join(f"A64(0x{struct.unpack('<I', i.bytes)[0]:08x})" for i in ins)
        what = "; ".join(f"{i.mnemonic} {i.op_str}" for i in ins)
        bad = [
            i
            for i in ins
            if i.mnemonic.startswith(("b", "adr", "cb", "tb"))
            or (i.mnemonic.startswith("ldr") and "#0x" in i.op_str and "[" not in i.op_str)
        ]
        return f"START({words}),   // {what}", bad
    out, n, bad = [], 0, []
    for i in b.dis(va, 12):
        out.append(i)
        n += i.size
        if "rip" in i.op_str or i.mnemonic in ("call", "jmp") or i.mnemonic.startswith("j"):
            bad.append(i)
        if n >= want:
            break
    raw = b.read(va, n)
    what = "; ".join(f"{i.mnemonic} {i.op_str}" for i in out)
    return f"START({', '.join(f'0x{x:02x}' for x in raw)}),   // {what}", bad


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    want = 14
    if "--start" in argv:
        k = argv.index("--start")
        want = int(argv[k + 1], 0)
        del argv[k : k + 2]
    b = Binary(argv[0])
    cmd, va = argv[1], int(argv[2], 16)
    if cmd in ("fn", "whole"):
        if cmd == "whole":
            s, e = b.bounds(va)
            if s != va:
                print(f"note: {va:#x} is inside the function at {s:#x}")
            n = e - va
        else:
            n = int(argv[3], 16) if len(argv) > 3 else 0x40
        print(f"{{{va:#x}, {n:#x}, 0x{fnv1a(b.read(va, n)):016x}}}")
        if cmd == "fn":
            line, bad = start_bytes(b, va, 16 if b.arm else want)
            print(line)
            for i in bad:
                print(f"warning: {i.address:#x} {i.mnemonic} {i.op_str}: can't move to a trampoline as it is")
    elif cmd == "bytes":
        n = int(argv[3], 0)
        raw = b.read(va, n)
        if b.arm and n % 4 == 0:
            print(
                "FROM(" + ", ".join(f"A64(0x{struct.unpack_from('<I', raw, k)[0]:08x})" for k in range(0, n, 4)) + ")"
            )
        else:
            print("FROM(" + ", ".join(f"0x{x:02x}" for x in raw) + ")")
    elif cmd == "dis":
        for i in b.dis(va, int(argv[3], 0) if len(argv) > 3 else 20):
            print(f"{i.address:#x}  {i.bytes.hex():24} {i.mnemonic} {i.op_str}")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
