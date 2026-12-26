# SPDX-License-Identifier: GPL-3.0-or-later
"""Follows pointers to one struct through a function's code: registers, stack slots, copies and calls (see structs.py).

It starts from what is known, such as "the first argument of this function points to a Button", and says which
instructions then read or write that struct, and at which offset. What it can't be sure of it forgets.
"""

import re

X86_ARGS = {"linux": ["rdi", "rsi", "rdx", "rcx", "r8", "r9"], "windows": ["rcx", "rdx", "r8", "r9"]}
X86_KEPT = {"rbx", "rbp", "r12", "r13", "r14", "r15"}
ARM_ARGS = ["x0", "x1", "x2", "x3", "x4", "x5", "x6", "x7"]
ARM_KEPT = {f"x{n}" for n in range(19, 30)}
SHORT = {f"{a}{b}x": f"r{b}x" for a in ("e", "") for b in "abcd"} | {f"{b}{c}": f"r{b}x" for b in "abcd" for c in "lh"}
SHORT |= {f"{a}{b}": f"r{b}" for a in ("e", "") for b in ("si", "di", "bp")} | {"esp": "rsp"}
SHORT |= {f"{b}l": f"r{b}" for b in ("si", "di", "bp", "sp")}
NUMBER = r"-?(?:0x[0-9a-f]+|\d+)"
PLACE = re.compile(rf"\[(\w+)(?:(?: ([+-]) |, #)({NUMBER}))?\](!)?")
READS_ONLY = {
    "cmp",
    "test",
    "push",
    "ucomiss",
    "comiss",
    "ucomisd",
    "comisd",
    "bt",
    "str",
    "strb",
    "strh",
    "stp",
    "stur",
    "sturb",
    "sturh",
    "stlr",
    "stlrb",
    "cbz",
    "cbnz",
    "tbz",
    "tbnz",
    "ccmp",
    "cmn",
    "tst",
    "fcmp",
    "prfm",
    "nop",
}


def full(reg):
    """The whole register: eax and al are rax, w8 is x8."""
    if reg in SHORT:
        return SHORT[reg]
    if re.fullmatch(r"r\d+[dwb]", reg):
        return reg[:-1]
    if re.fullmatch(r"w\d+", reg):
        return "x" + reg[1:]
    return reg


def number(text):
    return int(text, 0)


class Track:
    """Values: ("stack", k) is the address of the stack's byte k, ("struct", offset) an address in the struct, ("num", n)
    a number, ("load", number of the instruction, offset from the stack) what a stack slot held."""

    def __init__(self, img, fn, args=(), calls=None, size=0x1000, names=False):
        """args: the arguments (0 first, "out" for where the result goes, "back": the result is one) that point to the struct. calls: {function:
        such arguments of it}. size: the struct's, or more. names: give a value from elsewhere a name ("from", which),
        so a call that takes the struct tells what it was before too."""
        self.img, self.fn, self.size, self.calls = img, fn, size, calls or {}
        self.order = ARM_ARGS if img.arm else X86_ARGS[img.os]
        self.kept = ARM_KEPT if img.arm else X86_KEPT | ({"rsi", "rdi"} if img.os == "windows" else set())
        self.sp = "sp" if img.arm else "rsp"
        self.refs = {r.ins: r.target for r in fn.refs}
        self.names, self.known = names, set()  # known: the names that are the struct, with its offset from them
        self.start = {r: (("from", r), 0) for r in self.order} if names else {}
        self.start |= {self.reg(a): ("struct", 0) for a in args if self.reg(a)}
        size = frame_size(img, fn)[0]
        first = size if img.arm else size + 8 + (0x20 if img.os == "windows" else 0)
        many = len(self.order)
        self.given = {first + 8 * (a - many): ("struct", 0) for a in args if isinstance(a, int) and a >= many}
        self.slots = []  # (instruction, k): the struct lies at the stack's byte k around there
        self.at_call = []  # (instruction, function called, {register: value})
        self.uses = {}  # instruction -> offset into the struct
        self.where = {}  # instruction -> the address its memory operand has, as a value
        self.reads = {}  # instruction -> {(argument it reads, how much of it)}, with names
        self.through = {}  # instruction -> (stack slot that holds a pointer, how far from it is read or written)
        self.kept_self = set()  # instructions that write the struct's address to the stack
        self.puts = {}  # instruction -> the number it writes to memory
        self._run()
        self._named()
        self._slots()

    def reg(self, arg):
        if arg == "back":
            return None
        if self.img.arm:
            return "x8" if arg == "out" else self.order[arg]
        i = 0 if arg == "out" else arg
        return self.order[i] if i < len(self.order) else None

    def called(self, k):
        t = self.refs.get(k)
        return None if t is None else self.img.resolve(t)

    def _run(self):
        fn = self.fn
        writes = {}
        for i in fn.ins:
            for r in self.written(i):
                writes[r] = writes.get(r, 0) + 1
        state, coming, spilled = dict(self.start), {}, dict(self.given)
        steady = {}  # registers that get a value once and keep it
        alive = True
        for k, i in enumerate(fn.ins):
            if i.off in coming:
                before = coming.pop(i.off)
                if alive:
                    before.append(state)
                state = {r: v for r, v in before[0].items() if all(s.get(r) == v for s in before[1:])}
                alive = True
            elif not alive:
                state, alive = dict(steady), True
            state[self.sp] = ("stack", 0)
            m = PLACE.search(i.ops)
            address = self.address(state, m) if m and not i.name.startswith("lea") else None
            held = state.get(full(m[1])) if m else None
            if held and held[0] == "load":
                self.through[k] = held[2], number(m[3]) if m[3] else 0
            if address:
                self.where[k] = address
                if address[0] == "struct":
                    self.uses[k] = address[1]
            jump = re.search(r"~(-?0x[0-9a-f]+)", i.ops)
            if jump:
                to = i.off + number(jump[1])
                if to > i.off:
                    coming.setdefault(to, []).append(dict(state))
            if i.name == "call" and k + 1 < len(fn.ins) and fn.ins[k + 1].ops == "rsp, rax":
                continue  # Windows makes room for a large frame, and keeps the arguments
            if i.name in ("call", "bl", "blr"):
                self.at_call.append((k, self.called(k), dict(state)))
                state = {r: v for r, v in state.items() if r in self.kept}
                if "back" in self.calls.get(self.at_call[-1][1], ()):
                    state["x0" if self.img.arm else "rax"] = "struct", 0
                continue
            if i.name in ("jmp", "ret", "ud2", "int3", "b", "br", "brk") or i.name == "udf":
                if i.name in ("jmp", "b") and not jump:
                    self.at_call.append((k, self.called(k), dict(state)))
                alive = False
                continue
            if self.names:
                self.reading(i, k, state)
            value = self.value(i, k, state, m, spilled)
            fresh = value is None
            if self.names and fresh and self.new_value(i):
                value = ("from", k), 0
            if (
                value
                and not fresh
                and value[0] not in ("num", "load")
                and i.name in ("lea", "add")
                and not i.ops.startswith(self.sp)
            ):
                self.where[k] = value  # the address of a field
                if value[0] == "struct" and value[1]:
                    self.uses[k] = value[1]
            if address and i.name in ("mov", "str", "strb", "strh") and (n := self.stored(i, state)) is not None:
                self.puts[k] = n
            if fresh and m and address and address[0] == "stack" and i.name in ("mov", "str", "stp", "stur"):
                self.store(i, k, address, state, spilled)
            for r in self.written(i):
                state.pop(r, None)
            if value is not None:
                r = full(i.ops.split(",")[0])
                state[r] = value
                if writes.get(r) == 1 and r in self.kept:
                    steady[r] = value

    def address(self, state, m):
        base = state.get(full(m[1]))
        if base is None or base[0] in ("num", "load"):
            return None
        off = number(m[3]) * (-1 if m[2] == "-" else 1) if m[3] else 0
        return base[0], base[1] + off

    def written(self, i):
        if i.name in READS_ONLY or i.name[0] == "j" or not i.ops:
            return []
        parts = re.split(r", (?![^\[]*\])", i.ops)
        n = 2 if i.name in ("ldp", "xchg", "xadd", "ldpsw") else 1
        regs = [full(p) for p in parts[:n] if "[" not in p and "#" not in p]
        if "]!" in i.ops or re.search(r"\], #", i.ops):
            regs.append(full(PLACE.search(i.ops)[1]) if PLACE.search(i.ops) else "")
        return regs

    def value(self, i, k, state, m, spilled):
        """What the instruction puts into its first register, if that's something we follow."""
        parts = re.split(r", (?![^\[]*\])", i.ops)
        if len(parts) < 2 or "[" in parts[0]:
            return None
        if i.name == "lea" and m:
            return self.address(state, m)
        if i.name == "xor" and len(parts) == 2 and parts[0] == parts[1]:
            return "num", 0
        if i.name in ("mov", "movz", "movabs") and len(parts) == 2:
            what = parts[1].lstrip("#")
            if re.fullmatch(NUMBER, what):
                return "num", number(what)
            if "[" not in what:
                return state.get(full(what))
        if len(parts) == 4 and parts[3] == "lsl #12" and parts[2][0] == "#":  # ARM's large numbers
            parts = [*parts[:2], hex(number(parts[2].lstrip("#")) << 12)]
        if i.name in ("add", "sub") and len(parts) in (2, 3):
            base = state.get(full(parts[-2])) if len(parts) == 3 else state.get(full(parts[0]))
            what = parts[-1].lstrip("#")
            if base and base[0] not in ("num", "load") and re.fullmatch(NUMBER, what):
                return base[0], base[1] + number(what) * (-1 if i.name == "sub" else 1)
        if i.name in ("mov", "ldr", "ldur") and m and full(parts[0]) == parts[0]:
            a = self.address(state, m)
            if a and a[0] == "stack":
                return spilled.get(a[1], ("load", k, a[1]))
        return None

    @staticmethod
    def stored(i, state):
        """The number a store writes, one byte each, as bytes."""
        first, _, second = i.ops.partition(", ")
        reg, size = (first, 0) if "[" in second else (second, 0)
        width = re.match(r"(byte|word|dword|qword) ptr \[", first)
        if width:
            size = {"byte": 1, "word": 2, "dword": 4, "qword": 8}[width[1]]
        elif i.name in ("strb", "strh"):
            size = 1 if i.name == "strb" else 2
        else:
            return None
        if re.fullmatch(NUMBER, reg):
            n = number(reg)
        else:
            v = ("num", 0) if reg == "wzr" else state.get(full(reg))
            if not v or v[0] != "num":
                return None
            n = v[1]
        return (n & (1 << 8 * size) - 1).to_bytes(size, "little")

    def store(self, i, k, address, state, spilled):
        parts = re.split(r", (?![^\[]*\])", i.ops)
        regs = [parts[1]] if i.name == "mov" else parts[:-1]
        for n, r in enumerate(regs):
            v = state.get(full(r)) if full(r) == r else None
            if v and v[0] not in ("num", "load") and not (v[0] == "stack" and r == self.sp):
                spilled[address[1] + 8 * n] = v
                if v == ("struct", 0):
                    self.kept_self.add(k)
            else:
                spilled.pop(address[1] + 8 * n, None)

    def reading(self, i, k, state):
        """Which of the function's own arguments the instruction reads."""
        parts = re.split(r", (?![^\[]*\])", i.ops)
        if i.name not in READS_ONLY and "[" not in parts[0] and i.name[0] != "j":
            parts = parts[1:]
        for r in re.findall(r"\b[a-z]+\d*[a-z]?\b", ", ".join(parts)):
            v = state.get(full(r))
            if v and v[1] == 0 and isinstance(v[0], tuple) and isinstance(v[0][1], str):
                wide = "whole" if full(r) == r else "part"
                self.reads.setdefault(k, set()).add((v[0][1], wide))

    @staticmethod
    def new_value(i):
        first = i.ops.split(",")[0]
        return i.name in ("mov", "ldr", "ldur", "lea", "add") and "[" not in first and full(first) == first

    def _named(self):
        """Names that a call says are the struct, and what the code does with them."""
        for _k, to, state in self.at_call:
            for arg in self.calls.get(to, ()):
                v = state.get(self.reg(arg)) if arg != "back" else None
                if v and isinstance(v[0], tuple):
                    self.known.add(v)
        bases = {}
        for name, off in self.known:
            bases.setdefault(name, set()).add(off)
        for k, a in self.where.items():
            offs = bases.get(a[0])
            if offs and len(offs) == 1:
                off = a[1] - next(iter(offs))
                if 0 < off < self.size or (off == 0 and self.fn.ins[k].name not in ("lea", "add")):
                    self.uses[k] = off

    def _slots(self):
        """Where on the stack the struct lies: what is handed to a function that takes one, and copies of it."""
        for k, to, state in self.at_call:
            for arg in self.calls.get(to, ()):
                v = state.get(self.reg(arg))
                if v and v[0] == "stack":
                    self.slots.append((k, v[1]))
        for _ in range(4):
            known = len(self.slots)
            for k, _to, state in self.at_call:
                a, b, n = (state.get(self.reg(x)) for x in (0, 1, 2))
                if not n or n[0] != "num" or not 0x20 <= n[1] <= self.size:
                    continue
                # a copy from or to it: of the whole struct, or of its first part
                if a and b and a[0] == "stack" and (b == ("struct", 0) or self.here(b, k)):
                    self.add(k, a[1])
                if a and b and b[0] == "stack" and (a == ("struct", 0) or self.here(a, k)):
                    self.add(k, b[1])
            if len(self.slots) == known:
                break
        if not self.slots:
            return
        for k, a in self.where.items():
            if a[0] != "stack" or k in self.uses:
                continue
            near = [(abs(k - j), s) for j, s in self.slots if s <= a[1] < s + self.size]
            if near and self.fn.ins[k].name in ("lea", "add") and any(s == a[1] for _, s in near):
                continue  # the struct itself
            if near:
                self.uses[k] = a[1] - min(near, key=lambda x: (a[1] - x[1], x[0]))[1]

    def whole(self, value, k):
        """Is this the address of the struct?"""
        return value == ("struct", 0) or value in self.known or bool(value) and self.here(value, k)

    def here(self, value, k):
        return value[0] == "stack" and any(s == value[1] for _, s in self.slots)

    def add(self, k, slot):
        if (k, slot) not in self.slots:
            self.slots.append((k, slot))


def arguments(img, fn, deep=1):
    """The registers a function reads before it writes them, of those that bring arguments, and what it leaves in them for
    the first function it calls: how many it takes, at least."""
    order = ARM_ARGS + ["x8"] if img.arm else X86_ARGS[img.os]
    t = Track.__new__(Track)
    t.img = img
    found, todo, seen = set(), [(0, frozenset())], set()
    called = {r.ins: img.resolve(r.target) for r in fn.refs} if deep else {}
    called = {k: img.function(a) for k, a in called.items() if a is not None and img.index(a) is not None}
    while todo and len(seen) < 400:
        k, written = todo.pop()
        while k < len(fn.ins):
            if (k, written) in seen:
                break
            seen.add((k, written))
            i = fn.ins[k]
            writes = set(t.written(i))
            parts = re.split(r", (?![^\[]*\])", i.ops)
            plain = i.name in (
                "mov",
                "lea",
                "movz",
                "movzx",
                "movsxd",
                "movabs",
                "ldr",
                "ldrb",
                "ldrh",
                "ldp",
                "adrp",
                "adr",
                "cset",
            ) or (i.name == "xor" and parts[0] == parts[-1])
            text = ", ".join(parts[2 if i.name == "ldp" else 1 :]) if plain and "[" not in parts[0] else i.ops
            if i.name == "xor" and parts[0] == parts[-1]:
                text = ""
            saved = i.name in ("push", "stp") and not i.ops.startswith(tuple(order))
            for r in re.findall(r"\b[a-z]+\d*[a-z]?\b", text):
                r = full(r)
                if r in order and r not in written and not saved:
                    found.add(r)
            if i.name == "call" and k + 1 < len(fn.ins) and fn.ins[k + 1].ops == "rsp, rax":
                k += 1  # Windows makes room for a large frame, and keeps the arguments
                continue
            if i.name in ("call", "bl", "jmp", "b") and deep and k in called:
                found |= {r for r in arguments(img, called[k], deep - 1) if r not in written}
            if i.name in ("call", "bl", "blr", "ret", "ud2", "br", "brk"):
                break
            jump = re.search(r"~(-?0x[0-9a-f]+)", i.ops)
            written |= writes
            if jump:
                to = fn.at.get(i.off + number(jump[1]))
                if to is not None:
                    todo.append((to, written))
            if i.name in ("jmp", "b"):
                break
            k += 1
    return [r for r in order if r in found]


def frame_size(img, fn):
    """(how much a function's start takes off the stack, the instruction after that)."""
    size, end, last = 0, 0, None
    for k, i in enumerate(fn.ins[:40]):
        m = re.search(rf"\bsub (?:rsp|sp), (?:sp, )?#?({NUMBER})(, lsl #12)?$", f"{i.name} {i.ops}")
        if i.name == "push":
            size, end = size + 8, k + 1
        elif m:
            size, end = size + (number(m[1]) << (12 if m[2] else 0)), k + 1
        elif i.name == "sub" and i.ops == "rsp, rax" and last is not None:  # large frames on Windows
            size, end = size + last, k + 1
        elif img.arm and (m := re.search(rf"\[sp, #-({NUMBER})\]!", i.ops)):
            size, end = size + number(m[1]), k + 1
        elif i.name == "mov" and (m := re.fullmatch(rf"eax, ({NUMBER})", i.ops)):
            last = number(m[1])
        elif i.name[0] == "j" or i.name in ("ret", "b", "cbz", "cbnz", "tbz", "tbnz") or i.name.startswith("b."):
            break
    return size, end


def on_stack(img, fn):
    """The arguments a function reads from its caller's stack: their places, in 8 bytes each."""
    size, end = frame_size(img, fn)
    first = size if img.arm else size + 8 + (0x20 if img.os == "windows" else 0)
    t = Track(img, fn)
    return sorted(
        {
            (a[1] - first) // 8
            for k, a in t.where.items()
            if k >= end and a[0] == "stack" and a[1] >= first and not writes(fn.ins[k])
        }
    )


def writes(i):
    """Does it only write to memory?"""
    return (
        i.name in ("mov", "movaps", "movups", "movss", "movsd", "movq")
        and "[" in i.ops.split(",")[0]
        or (i.name.startswith("st"))
    )
