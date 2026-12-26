# SPDX-License-Identifier: GPL-3.0-or-later
"""A Phoenix program of any OS, as port.py needs it: Linux and Windows x86-64, macOS arm64.
Addresses are the tables' own: vaddr in ELF and Mach-O, RVA in PE. Needs capstone and numpy.
"""

import bisect
import mmap
import re
import struct
from collections import namedtuple

import capstone
import numpy as np

# A place in a function that holds an address outside it: `at` and `size` are the bytes, `kind` how it's
# written ("rel" x86-64; "b26", "b19", "b14", "adr", "lo12" arm64), `extra` what the kind needs, `target` the
# address.
Ref = namedtuple("Ref", "ins at kind extra target")
Ins = namedtuple("Ins", "off size name ops")


def fnv1a(b):
    h = 0xCBF29CE484222325
    for x in b:
        h = ((h ^ x) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


def signed(v, bits):
    return v - (1 << bits) if v >> (bits - 1) & 1 else v


class Section:
    def __init__(self, name, va, size, off, filesz, code):
        self.name, self.va, self.size, self.off, self.filesz, self.code = name, va, size, off, filesz, code


class Function:
    """`mask` is 0 where an address is written."""

    def __init__(self, start, code, mask, ins, refs):
        self.start, self.code, self.mask, self.ins, self.refs = start, code, mask, ins, refs
        self.fixed = len(mask) - mask.count(0)  # bytes that don't depend on where things are
        self.at = {i.off: k for k, i in enumerate(ins)}


FULL = {f"{a}{b}x": f"r{b}x" for a in ("e", "") for b in "abcd"} | {f"{b}{c}": f"r{b}x" for b in "abcd" for c in "lh"}
FULL |= {f"{a}{b}": f"r{b}" for a in ("e", "") for b in ("si", "di", "bp", "sp")}
FULL |= {f"{b}l": f"r{b}" for b in ("si", "di", "bp", "sp")}


class ThreadLocals:
    """Follows one x86-64 function's instructions: which registers hold the start of the thread's own variables? Where
    one of those is from there is a number the linker chose."""

    def __init__(self, windows):
        self.windows, self.start, self.table = windows, set(), set()

    def step(self, name, ops):
        """The number in this instruction, or None."""
        found = None
        m = re.search(r"\[(\w+) ([+-]) (0x[0-9a-f]+|\d+)\]", ops)
        if m and m[1] in self.start:
            found = int(m[2] + m[3].removeprefix("0x"), 16 if m[3].startswith("0x") else 10)
        to, _, what = ops.partition(", ")
        start = what == "qword ptr fs:[0]"
        if self.windows:
            m = re.fullmatch(r"qword ptr \[(\w+) \+ \w+\*8\]", what)
            start = bool(m) and m[1] in self.table
        if name == "call":
            keep = {"rbx", "rbp", "r12", "r13", "r14", "r15"} | ({"rsi", "rdi"} if self.windows else set())
            self.start &= keep
            self.table &= keep
        elif name in ("ret", "jmp", "ud2", "int3"):
            self.start, self.table = set(), set()
        elif name not in ("cmp", "test", "push"):
            regs = to if name != "xchg" else ops
            for r in re.findall(r"\w+", regs) if "[" not in regs else ():
                r = FULL.get(r, re.sub(r"^(r\d+)[dwb]$", r"\1", r))
                self.start.discard(r)
                self.table.discard(r)
        if name == "mov" and start:
            self.start.add(to)
        elif name == "mov" and self.windows and what == "qword ptr gs:[0x58]":
            self.table.add(to)
        return found if found is not None and not -128 <= found < 128 else None


class Binary:
    def __init__(self, path):
        self.path = str(path)
        with open(path, "rb") as f:
            self.m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        self.u8 = np.frombuffer(self.m, dtype=np.uint8)
        self.sections, self.arm, self.base = [], False, 0
        head = self.m[:4]
        if head == b"\x7fELF":
            self.os = "linux"
            self._elf()
        elif head[:2] == b"MZ":
            self.os = "windows"
            self._pe()
        elif head == b"\xcf\xfa\xed\xfe":
            self.os = "mac"
            self._macho()
        else:
            raise SystemExit(
                f"{path}: not an ELF, PE or arm64 Mach-O program (a universal Mac file: cut out its arm64 part)"
            )
        self._ordered = sorted((s for s in self.sections if s.size), key=lambda s: s.va)
        self._vas = [s.va for s in self._ordered]
        order = np.lexsort((self.ends, self.starts))
        self.starts, self.ends = self.starts[order], self.ends[order]
        keep = np.concatenate((self.starts[1:] != self.starts[:-1], [True])) & (self.ends > self.starts)
        self.starts, self.ends = self.starts[keep], self.ends[keep]
        self._by_size = np.argsort(self.ends - self.starts, kind="stable")
        self._sizes = (self.ends - self.starts)[self._by_size]
        order = np.argsort(self.slots, kind="stable")
        self.slots, self.values = self.slots[order], self.values[order]
        self._by_value = np.argsort(self.values, kind="stable")
        self._sorted_values = self.values[self._by_value]
        mode = (
            (capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM) if self.arm else (capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        )
        self.md = capstone.Cs(*mode)
        self.md.skipdata = True
        self._functions = {}

    # the three file formats: sections, function bounds, pointers (slots) and what they hold (values)

    def _elf(self):
        m = self.m
        if struct.unpack_from("<H", m, 18)[0] != 62:
            raise SystemExit(f"{self.path}: only x86-64 Linux programs are supported")
        (shoff,) = struct.unpack_from("<Q", m, 0x28)
        entsize, num, names = struct.unpack_from("<HHH", m, 0x3A)
        heads = [struct.unpack_from("<IIQQQQ", m, shoff + i * entsize) for i in range(num)]
        for name, kind, flags, va, off, size in heads:
            if flags & 2 and va and not flags & 0x400:  # in memory, not thread-local
                s = heads[names][4] + name
                text = m[s : m.find(b"\0", s)].decode()
                self.sections.append(Section(text, va, size, off, 0 if kind == 8 else size, bool(flags & 4)))
        hdr = self.section(".eh_frame_hdr")
        if self.m[hdr.off : hdr.off + 4] != b"\x01\x1b\x03\x3b":
            raise SystemExit(f"{self.path}: an .eh_frame_hdr of another shape")
        (n,) = struct.unpack_from("<I", m, hdr.off + 8)
        t = np.frombuffer(m, dtype="<i4", count=2 * n, offset=hdr.off + 12).reshape(-1, 2).astype(np.int64) + hdr.va
        self.starts = t[:, 0]
        eh = self.section(".eh_frame")
        self.ends = self.starts + self._u32(t[:, 1] - eh.va + eh.off + 12)
        rela = self.section(".rela.dyn")
        r = np.frombuffer(m, dtype="<u8", count=rela.size // 24 * 3, offset=rela.off).reshape(-1, 3)
        r = r[r[:, 1] == 8]  # R_X86_64_RELATIVE
        self.slots, self.values = r[:, 0].astype(np.int64), r[:, 2].astype(np.int64)

    def _pe(self):
        m = self.m
        (nt,) = struct.unpack_from("<I", m, 0x3C)
        machine, num = struct.unpack_from("<HH", m, nt + 4)
        if machine != 0x8664:
            raise SystemExit(f"{self.path}: only x86-64 Windows programs are supported")
        (optsize,) = struct.unpack_from("<H", m, nt + 20)
        (self.base,) = struct.unpack_from("<Q", m, nt + 48)
        for i in range(num):
            p = nt + 24 + optsize + 40 * i
            size, va, raw, off = struct.unpack_from("<IIII", m, p + 8)
            (flags,) = struct.unpack_from("<I", m, p + 36)
            name = m[p : p + 8].rstrip(b"\0").decode()
            self.sections.append(Section(name, va, size, off, min(size, raw), bool(flags & 0x20000000)))
        s = self.section(".pdata")
        t = np.frombuffer(m, dtype="<u4", count=s.filesz // 12 * 3, offset=s.off).reshape(-1, 3).astype(np.int64)
        t = t[t[:, 0] > 0]
        self.starts, self.ends = t[:, 0], t[:, 1]
        self._leaves()
        self._pointers([s for s in self.sections if s.name in (".rdata", ".data")], lambda q: q - self.base)

    def _macho(self):
        m = self.m
        if struct.unpack_from("<i", m, 4)[0] != 0x0100000C:
            raise SystemExit(f"{self.path}: only arm64 Mac programs are supported")
        self.arm = True
        (ncmds,) = struct.unpack_from("<I", m, 16)
        p, found = 32, None
        for _ in range(ncmds):
            cmd, size = struct.unpack_from("<II", m, p)
            if cmd == 0x19:  # LC_SEGMENT_64
                segment = m[p + 8 : p + 24].rstrip(b"\0").decode()
                if segment == "__TEXT":
                    (self.base,) = struct.unpack_from("<Q", m, p + 24)
                (n,) = struct.unpack_from("<I", m, p + 64)
                for q in range(p + 72, p + 72 + 80 * n, 80):
                    name = m[q : q + 16].rstrip(b"\0").decode()
                    va, sz, off, _al, _ro, _nr, flags = struct.unpack_from("<QQIIIII", m, q + 32)
                    empty = flags & 0xFF in (1, 12, 0x12)  # zero-filled
                    self.sections.append(
                        Section(f"{segment},{name}", va, sz, off, 0 if empty else sz, bool(flags & 0x80000400))
                    )
            elif cmd == 0x26:  # LC_FUNCTION_STARTS
                found = struct.unpack_from("<II", m, p + 8)
            p += size
        b = self.u8[found[0] : found[0] + found[1]]
        last = np.nonzero(b < 0x80)[0]
        first = np.concatenate(([0], last[:-1] + 1))
        nth = np.arange(last[-1] + 1) - np.repeat(first, last - first + 1)
        steps = np.add.reduceat((b[: last[-1] + 1] & 0x7F).astype(np.int64) << (7 * nth), first)
        stop = np.nonzero(steps == 0)[0]
        steps = steps[: stop[0]] if len(stop) else steps
        self.starts = self.base + np.cumsum(steps)
        limit = max(s.va + s.size for s in self.sections if s.code)
        self.ends = np.concatenate((self.starts[1:], [limit]))
        # chained fixups: the low 36 bits are the target, the top bit marks an import
        low = (1 << 36) - 1
        data = [s for s in self.sections if s.name.startswith(("__DATA_CONST,", "__DATA,")) and s.filesz]
        self._pointers(
            data, lambda q: np.where(q < 0, 0, np.where(q & low < self.base, (q & low) + self.base, q & low))
        )

    def _pointers(self, sections, decode):
        """Aligned words that hold an address of this program."""
        top = max(s.va + s.size for s in self.sections)
        bottom = min(s.va for s in self.sections)
        slots, values = [], []
        for s in sections:
            skip = -s.va % 8
            q = np.frombuffer(self.m, dtype="<i8", count=(s.filesz - skip) // 8, offset=s.off + skip)
            v = decode(q)
            i = np.nonzero((v >= bottom) & (v < top) & (q != 0))[0]
            slots.append(s.va + skip + 8 * i.astype(np.int64))
            values.append(v[i])
        self.slots, self.values = np.concatenate(slots), np.concatenate(values)

    def _leaves(self):
        """Windows lists no bounds for functions without a stack frame: add each run of code between two
        known functions, cut where int3 padding ends at a multiple of 16."""
        order = np.argsort(self.starts, kind="stable")
        starts, ends = self.starts[order], self.ends[order]
        reach = np.maximum.accumulate(ends)
        text = self.section(".text")
        lows = np.concatenate(([text.va], reach))
        highs = np.concatenate((starts, [text.va + text.filesz]))
        new = []
        for k in np.nonzero(highs - lows > 0)[0].tolist():
            lo, hi = int(lows[k]), int(highs[k])
            gap = self.m[text.off + lo - text.va : text.off + hi - text.va]
            if not gap.strip(b"\xcc"):
                continue
            for run in re.finditer(rb"[^\xcc](?:.*?[^\xcc])??(?=\xcc+|$)", gap, re.S):
                a = lo + run.start()
                if a % 16 == 0 or run.start() == 0:
                    new.append((a, lo + run.end()))
                elif new:  # an int3 inside the one before
                    new[-1] = (new[-1][0], lo + run.end())
        if new:
            t = np.array(new, dtype=np.int64)
            self.starts, self.ends = np.concatenate((starts, t[:, 0])), np.concatenate((ends, t[:, 1]))

    def _u32(self, off):
        return sum(self.u8[off + k].astype(np.int64) << (8 * k) for k in range(4))

    # reading

    def section(self, name):
        return next(s for s in self.sections if s.name == name)

    def section_of(self, va):
        i = bisect.bisect_right(self._vas, va) - 1
        s = self._ordered[i] if i >= 0 else None
        return s if s and va < s.va + s.size else None

    def is_code(self, va):
        s = self.section_of(va)
        return bool(s and s.code)

    def offset(self, va, n=1):
        s = self.section_of(va)
        return s.off + va - s.va if s and va + n <= s.va + s.filesz else None

    def read(self, va, n):
        o = self.offset(va, n)
        return b"" if o is None else self.m[o : o + n]

    def pointer(self, slot):
        """The address held at slot, or None."""
        i = np.searchsorted(self.slots, slot)
        return int(self.values[i]) if i < len(self.slots) and self.slots[i] == slot else None

    def slots_of(self, value):
        a, b = np.searchsorted(self._sorted_values, [value, value + 1])
        return self.slots[self._by_value[a:b]].tolist()

    def index(self, start):
        """The number of the function that starts there, or None."""
        i = int(np.searchsorted(self.starts, start))
        return i if i < len(self.starts) and self.starts[i] == start else None

    def bounds(self, va):
        """(start, end) of the function around va, or None."""
        i = int(np.searchsorted(self.starts, va, side="right")) - 1
        while i >= 0:
            s, e = int(self.starts[i]), int(self.ends[i])
            if va < e:
                return s, e
            if va - s > 1 << 20:
                break
            i -= 1
        return None

    def functions_with(self, offset):
        """The starts of the functions that may use this offset of something."""
        found = set()
        for s in [s for s in self.sections if s.code]:
            raw = self.u8[s.off : s.off + s.filesz]
            if self.arm:  # ldr, str and their kin: [x?, #offset], counted in units of what they load
                words = raw[: len(raw) // 4 * 4].view("<u4")
                unit = np.where(words & 0x4800000 == 0x4800000, 4, words >> 30)
                hit = (words & 0x3B000000 == 0x39000000) & ((words >> 10 & 0xFFF) << unit == offset)
                hit |= words & 0xFFFFFFE0 == 0x52800000 | offset << 5  # mov w?, #offset
                at = 4 * np.flatnonzero(hit)
            else:
                want, at = offset.to_bytes(4, "little"), None
                for k, x in enumerate(want):
                    hit = raw[k : len(raw) - 3 + k] == x
                    at = hit if at is None else at & hit
                at = np.flatnonzero(at)
            found |= {b[0] for x in at if (b := self.bounds(s.va + int(x)))}
        return sorted(f for f in found if self.index(f) is not None)

    def same_size(self, size):
        """The starts of all functions of that size."""
        a, b = np.searchsorted(self._sizes, [size, size + 1])
        return self.starts[self._by_size[a:b]]

    def function(self, start, end=None):
        if end is None:
            k = self.index(start)
            end = int(self.ends[k])
        key = (start, end)
        if key not in self._functions:
            code = self.read(start, end - start)
            self._functions[key] = (self._arm if self.arm else self._x86)(start, code)
        return self._functions[key]

    # instructions

    def _x86(self, start, code):
        end = start + len(code)
        mask, ins, refs = bytearray(b"\xff" * len(code)), [], []
        own = ThreadLocals(self.os == "windows")
        for addr, size, name, ops in self.md.disasm_lite(code, start):
            off = addr - start
            field = None
            if disp := own.step(name, ops):  # moves with every build, as an address does
                at = code.find(struct.pack("<i", disp), off, off + size)
                if at >= 0:
                    mask[at : at + 4] = b"\0\0\0\0"
                    ops = re.sub(r" [+-] (0x[0-9a-f]+|\d+)\]", " + @]", ops)
            if "rip" in ops:
                m = re.search(r"\[rip(?: ([+-]) (0x[0-9a-f]+|\d+))?\]", ops)
                if m:
                    disp = int((m.group(1) or "+") + (m.group(2) or "0"), 0)
                    want = struct.pack("<i", disp)
                    tail = next((t for t in (0, 1, 2, 4) if code[off + size - t - 4 : off + size - t] == want), None)
                    if tail is not None:
                        field = size - tail - 4
                        target = addr + size + disp
                        ops = ops[: m.start()] + "[@]" + ops[m.end() :]
            elif name[0] in "cj" and (name == "call" or name[0] == "j") and ops.startswith("0x"):
                target = int(ops, 16)
                if not start <= target < end:
                    if size >= 5:
                        field = size - 4
                    ops = "@"
                else:
                    ops = f"~{target - addr:#x}"
            if field is not None:
                refs.append(Ref(len(ins), off + field, "rel", size - field, target))
                mask[off + field : off + field + 4] = b"\0\0\0\0"
            ins.append(Ins(off, size, name, ops))
        return Function(start, code, bytes(mask), ins, refs)

    def _arm(self, start, code):
        end = start + len(code)
        n = len(code) // 4
        words = struct.unpack_from(f"<{n}I", code)
        masks = [0xFFFFFFFF] * n
        refs, pages = [], {}  # pages: register -> (number of its adrp, page, sure)
        note = {}
        for k, w in enumerate(words):
            pc = start + 4 * k
            kind = extra = target = None
            if w & 0x7C000000 == 0x14000000:  # b, bl
                kind, field, target = "b26", 0x03FFFFFF, pc + 4 * signed(w & 0x3FFFFFF, 26)
            elif w & 0xFF000000 == 0x54000000 or w & 0x7E000000 == 0x34000000 or w & 0x3B000000 == 0x18000000:
                kind, field, target = "b19", 0x00FFFFE0, pc + 4 * signed(w >> 5 & 0x7FFFF, 19)
            elif w & 0x7E000000 == 0x36000000:  # tbz, tbnz
                kind, field, target = "b14", 0x0007FFE0, pc + 4 * signed(w >> 5 & 0x3FFF, 14)
            elif w & 0x9F000000 == 0x10000000:
                kind, field, target = "adr", 0x60FFFFE0, pc + signed((w >> 5 & 0x7FFFF) << 2 | w >> 29 & 3, 21)
            elif w & 0x9F000000 == 0x90000000:  # adrp
                page = (pc & ~0xFFF) + (signed((w >> 5 & 0x7FFFF) << 2 | w >> 29 & 3, 21) << 12)
                masks[k] = 0x9F00001F
                pages[w & 31] = (k, page, True)
                note[k] = "page"
                continue
            if kind:
                if start <= target < end:
                    note[k] = target - pc
                else:
                    masks[k] &= ~field & 0xFFFFFFFF
                    refs.append(Ref(k, 4 * k, kind, None, target))
                    note[k] = None
                if kind == "b26" and w >> 31:  # bl: a call keeps x19..x29
                    pages = {r: p for r, p in pages.items() if 19 <= r <= 29}
                elif kind == "b26":
                    pages = {r: (a, p, False) for r, (a, p, _s) in pages.items()}
                continue
            rn, scale = w >> 5 & 31, None
            if w & 0x7FC00000 == 0x11000000:  # add, no shift
                scale = 0
            elif w & 0x3B000000 == 0x39000000:  # load or store, unsigned offset
                scale = 4 if w >> 26 & 1 and w >> 23 & 1 and w >> 30 == 0 else w >> 30
            if scale is not None and rn in pages:
                adrp, page, sure = pages[rn]
                masks[k] = 0xFFC003FF
                extra = (4 * adrp, scale, sure)
                refs.append(Ref(k, 4 * k, "lo12", extra, page + ((w >> 10 & 0xFFF) << scale)))
                note[k] = None
            # registers it writes no longer hold a page
            group = w >> 25 & 15
            if group in (8, 9, 5, 13):  # arithmetic
                pages.pop(w & 31, None)
            elif group & 5 == 4 and not w >> 26 & 1:  # loads (a store's registers keep theirs)
                pair = w >> 27 & 7 == 5 and not w >> 25 & 1 and w >> 28 & 3 == 2
                if w >> 22 & (1 if pair else 3):
                    pages.pop(w & 31, None)
                    if pair:
                        pages.pop(w >> 10 & 31, None)
            elif group & 14 == 10:  # branches and system
                if w & 0xFFFFFC1F == 0xD63F0000:  # blr
                    pages = {r: p for r, p in pages.items() if 19 <= r <= 29}
                elif w & 0xFE000000 == 0xD6000000 or w & 0xFFE00000 == 0xD4200000:  # br, ret, brk
                    pages = {r: (a, p, False) for r, (a, p, _s) in pages.items()}
        ins = []
        for addr, size, name, ops in self.md.disasm_lite(code, start):
            k = (addr - start) // 4
            if k in note:
                ops = re.sub(r"#?-?0x[0-9a-f]+$", f"~{note[k]:#x}" if isinstance(note[k], int) else "@", ops)
                if note[k] is None and "[" in ops:
                    ops = re.sub(r", #(0x[0-9a-f]+|\d+)\]", ", @]", ops)
                elif note[k] is None:
                    ops = re.sub(r"#(0x[0-9a-f]+|\d+)$", "@", ops)
            ins.append(Ins(addr - start, size, name, ops))
        mask = struct.pack(f"<{n}I", *masks) + b"\xff" * (len(code) - 4 * n)
        return Function(start, code, mask, ins, refs)

    def target(self, start, ref):
        """What the same place in the function at `start` refers to."""
        at = start + ref.at
        raw = self.read(at, 4)
        if len(raw) < 4:
            return None
        if ref.kind == "rel":
            return at + ref.extra + struct.unpack("<i", raw)[0]
        (w,) = struct.unpack("<I", raw)
        if ref.kind == "b26":
            return at + 4 * signed(w & 0x3FFFFFF, 26)
        if ref.kind == "b19":
            return at + 4 * signed(w >> 5 & 0x7FFFF, 19)
        if ref.kind == "b14":
            return at + 4 * signed(w >> 5 & 0x3FFF, 14)
        if ref.kind == "adr":
            return at + signed((w >> 5 & 0x7FFFF) << 2 | w >> 29 & 3, 21)
        adrp, scale, _sure = ref.extra
        (p,) = struct.unpack("<I", self.read(start + adrp, 4))
        page = (start + adrp & ~0xFFF) + (signed((p >> 5 & 0x7FFFF) << 2 | p >> 29 & 3, 21) << 12)
        return page + ((w >> 10 & 0xFFF) << scale)

    def resolve(self, va):
        """Follows a GOT slot, and stubs that only jump on, to what is really meant."""
        for _ in range(3):
            s = self.section_of(va)
            if s is None:
                return va
            if s.name == ".got" or s.name.endswith(",__got"):
                held = self.pointer(va)
                if held is None:
                    return va
                va = held
            elif s.code and self.arm:
                b = self.read(va, 12)
                w = struct.unpack("<3I", b) if len(b) == 12 else (0, 0, 0)
                if w[0] & 0xFC000000 == 0x14000000:
                    va = va + 4 * signed(w[0] & 0x3FFFFFF, 26)
                elif w[0] & 0x9F00001F == 0x90000010 and w[1] & 0xFFC003FF == 0x91000210 and w[2] == 0xD61F0200:
                    va = self.target(va, Ref(0, 4, "lo12", (0, 0, True), 0))
                else:
                    return va
            elif s.code and self.read(va, 1) == b"\xe9":
                va = va + 5 + struct.unpack("<i", self.read(va + 1, 4))[0]
            else:
                return va
        return va

    # searching all the code

    def refs_to(self, targets):
        """{target: [code address of the field that refers to it]}, in one pass over the code."""
        wanted = sorted(set(targets))
        out = {t: [] for t in wanted}
        if wanted:
            for s in self.sections:
                if s.code and s.filesz > 64:
                    (self._arm_refs if self.arm else self._x86_refs)(s, wanted, out)
        return out

    def _x86_refs(self, s, wanted, out):
        # the bytes after the field (0, or an immediate's 1, 2, 4) are part of the distance
        table = np.zeros(1 << 20, dtype=bool)
        exact = {}
        for t in wanted:
            for tail in (0, 1, 2, 4):
                exact.setdefault(t - tail, []).append((t, tail))
                table[t - tail & 0xFFFFF] = True
        step = 1 << 22
        for lo in range(0, s.filesz - 4, step):
            for shift in range(4):
                count = (min(step, s.filesz - lo) - shift) // 4
                if count <= 0:
                    continue
                d = np.frombuffer(self.m, dtype="<i4", count=count, offset=s.off + lo + shift)
                ends = np.arange(count, dtype=np.int32) * 4 + np.int32(lo + shift + 4)
                near = ((d + ends) + np.int32(s.va & 0xFFFFF)) & 0xFFFFF  # wraps, but the low bits are right
                for k in np.nonzero(table[near])[0].tolist():
                    at = s.va + lo + shift + 4 * k
                    for t, tail in exact.get(at + 4 + int(d[k]), ()):
                        a, b = self.read(at - 2, 2)
                        memory = b & 0xC7 == 0x05
                        if memory or (tail == 0 and (b in (0xE8, 0xE9) or (a == 0x0F and b & 0xF0 == 0x80))):
                            out[t].append(at)

    def _arm_refs(self, s, wanted, out):
        w = np.frombuffer(self.m, dtype="<u4", count=s.filesz // 4, offset=s.off)
        near = np.array(wanted, dtype=np.int64)
        i = np.nonzero((w & 0x7C000000) == 0x14000000)[0]
        imm = (w[i] & 0x3FFFFFF).astype(np.int64)
        to = s.va + 4 * i.astype(np.int64) + 4 * np.where(imm >> 25, imm - (1 << 26), imm)
        for k in np.nonzero(np.isin(to, near))[0].tolist():
            out[int(to[k])].append(s.va + 4 * int(i[k]))
        i = np.nonzero((w & 0x9F000000) == 0x90000000)[0]
        v = w[i].astype(np.int64)
        imm = (v >> 5 & 0x7FFFF) << 2 | v >> 29 & 3
        page = (s.va + 4 * i.astype(np.int64) & ~0xFFF) + (np.where(imm >> 20, imm - (1 << 21), imm) << 12)
        by_page = {}
        for t in wanted:
            by_page.setdefault(t & ~0xFFF, []).append(t)
        for k in np.nonzero(np.isin(page, np.array(sorted(by_page))))[0].tolist():
            first, reg = int(i[k]), int(w[i[k]]) & 31
            for j in range(first + 1, min(first + 24, len(w))):
                x = int(w[j])
                if x >> 5 & 31 != reg:
                    continue
                if x & 0x7FC00000 == 0x11000000:
                    scale = 0
                elif x & 0x3B000000 == 0x39000000:
                    scale = 4 if x >> 26 & 1 and x >> 23 & 1 and x >> 30 == 0 else x >> 30
                else:
                    continue
                t = int(page[k]) + ((x >> 10 & 0xFFF) << scale)
                if t in out:
                    out[t].append(s.va + 4 * j)
                break

    def find_bytes(self, needle, code=False, limit=50):
        """Addresses of every copy of needle in the data (or the code)."""
        out = []
        for s in self.sections:
            if s.code != code or not s.filesz or s.name in (".eh_frame", ".rela.dyn", ".reloc", ".pdata", ".rsrc"):
                continue
            p = s.off
            while len(out) < limit:
                p = self.m.find(needle, p, s.off + s.filesz)
                if p < 0:
                    break
                out.append(s.va + p - s.off)
                p += 1
        return out
