# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes the fingerprints oncord finds its places in a new Phoenix with (preload/core/find.c).

    python -I tools/re/prints.py PROGRAM            # PROGRAM: the newest build the tables know, or the one in builds_canary.h
    python -I tools/re/prints.py PROGRAM --check    # only: does the header still have all of it?

A function's print is its size and a hash of its code without the addresses in it. That is enough for a function whose
code is in the program once; one use of it, if there is any, is a second opinion. The others, and all data, have

    uses    up to three unchanged functions that use them, and where in their code
    near    the functions before and after it

Data that no such function uses is looked for by its bytes.

Run it for each system after every change to its tables. Needs capstone and numpy.
"""

import argparse
import re
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from binary import Binary, fnv1a
from match import SMALL, Matcher
from tables import HEX, LISTS, OTHER_FILE, TRIPLE, Porter, closing, other_version, to_bytes

FILES = {
    "linux": "preload/core/prints_linux.h",
    "windows": "windows/native_prints.h",
    "mac": "macos/native_prints.h",
}
CANARY = {
    "linux": "preload/core/prints_canary_linux.h",
    "windows": "windows/native_prints_canary.h",
    "mac": "macos/native_prints_canary.h",
}
MOST_USES = 3
MOST_NEAR = 24  # functions on each side
ENOUGH = 12  # users to choose from
LOW = {"linux": 0, "windows": 0, "mac": 1 << 32}  # prints have 32-bit addresses from here
KINDS = {"rel": 0, "got": 1, "b26": 2, "lo12": 3}  # as enum use_kind in find.c


class Copies(Matcher):
    """Finds a function's copies as find.c does, which doesn't look where the addresses in the code lead."""

    def users(self, addr):
        """As Matcher's, but as far as the caller wants to go."""
        held = self.held(self.old, addr)  # (a slot's uses are listed under what it holds)
        self.need_sites([held])
        by_fn = {}
        for site in self._sites[held]:
            if b := self.old.bounds(site):
                by_fn.setdefault(b, []).append(site)
        for (s, e), sites in sorted(by_fn.items(), key=lambda x: (x[0][1] - x[0][0] < 64, x[0][1] - x[0][0])):
            fn = self.old.function(s, e)
            for r in fn.refs:
                if s + r.at in sites and addr in (r.target, self.held(self.old, r.target)):
                    yield fn, r

    def places_fit(self, img, fn, start):
        return True


def wanted(porter):
    """({address: names} of the code, of the data, {address of a patch: its fixes}, {address: size}) in the tables.
    A fix: (offset, bytes from there to the instruction's end, the address it should lead to or 0 for "as it is")."""
    img, code, data, fixes, sizes = porter.old, {}, {}, {}, {}

    def add(addr, name):
        (code if img.is_code(addr) else data).setdefault(addr, set()).add(name)

    def patch(t, at, before, after):
        add(at, t.name)
        fixes[at] = []
        b = img.bounds(at)
        inside = [(r.at - (at - b[0]), r) for r in img.function(*b).refs if -4 < r.at - (at - b[0]) < len(before)]
        for off, _ in inside:
            if off < 0 or off + 4 > len(before):
                raise SystemExit(f"{t.name}: the patch at {at:#x} ends inside an address")
            if before[off : off + 4] == after[off : off + 4]:
                fixes[at].append((off, 0, 0))
        kept = {off for off, _, _ in fixes[at]}
        # what the new instructions use: from their own code, or from the old ones' if only an address changes
        new = [(r.at, r, r.target) for r in porter.snippet(after, at).refs]
        if not new:
            new = [
                (off, r, at + off + r.extra + struct.unpack_from("<i", after, off)[0])
                for off, r in inside
                if off not in kept and r.kind == "rel"
            ]
        for off, r, to in new:
            if off in kept or b[0] <= to < b[1]:  # (inside the same function)
                continue
            if r.kind != "rel":
                raise SystemExit(f"{t.name}: the patch at {at:#x} has an address of a kind find.c can't write")
            fixes[at].append((off, r.extra, to))
            add(to, t.name)

    for t in porter.tables:
        for p in t.parts:
            plain = porter.plain[p.path][p.start : p.end]
            friends = any(a == "FRIEND_PATCHES" and (n, f) == (p.name, p.path) for n, f, a, _ in LISTS)
            pattern = r"(0x[0-9a-f]+), \d+, (?=\{)" if friends else rf"\{{({HEX}),\s*FROM(?=\()"
            for m in re.finditer(pattern, plain):
                b = closing(plain, m.end())
                c = re.compile(r"\{" if friends else r"TO\(").search(plain, b).end() - 1
                patch(t, int(m[1], 16), to_bytes(plain[m.end() : b]), to_bytes(plain[c : closing(plain, c)]))
            for m in TRIPLE.finditer(plain):
                add(int(m[1], 16), t.name)
                sizes[int(m[1], 16)] = int(m[3], 16)
            if t.name == "oncord":
                rest = re.sub(TRIPLE, "", plain)  # struct build's fields, and the page title's text on Windows
                for x in re.findall(rf"{HEX}\b", rest):
                    if int(x, 16) >= 0x100000 and img.section_of(int(x, 16)):
                        add(int(x, 16), t.name)
    return code, data, fixes, sizes


class Prints:
    def __init__(self, img, root, version):
        self.img, self.m = img, Copies(img, img)
        self.porter = Porter(root, self.m, version, None)
        self.porter.collect()
        self.code, self.data, self.fixes, self.sizes = wanted(self.porter)
        self.version, self.known, self.lost = version, {}, []
        # the functions in the order find.c sees them: without those that Windows doesn't list
        self.order = img.starts
        if img.os == "windows":
            s = img.section(".pdata")
            self.order = sorted({x for x in struct.unpack_from(f"<{s.filesz // 12 * 3}I", img.m, s.off)[::3] if x})
        self.nth = {int(a): i for i, a in enumerate(self.order)}
        self.uses, self.near, self.targets = {}, {}, set()
        self.build()

    def alone(self, start):
        """Is this code in the program once, and enough of it to be sure?"""
        if start not in self.known:
            fn = self.img.function(start)
            self.known[start] = start in self.nth and fn.fixed >= SMALL and len(self.m.candidates(self.img, fn)) == 1
        return self.known[start]

    def users(self, addr, copies=False):
        """Up to three places that use addr, in functions that are there once. copies: or in one of a few copies."""
        out, seen = [], set()
        for fn, r in self.m.users(addr):
            if len(out) >= ENOUGH:
                break
            if fn.start in seen or self.img.index(fn.start) is None:
                continue
            if not self.alone(fn.start):
                if not copies or fn.fixed < SMALL or not self.around(fn.start):
                    continue
            got = r.target != addr
            if r.kind not in ("rel", "b26", "lo12") or (got and self.img.os != "linux"):
                continue
            more = r.extra if r.kind == "rel" else (r.at - r.extra[0]) // 4 if r.kind == "lo12" else 0
            if not 0 <= more < 1 << 16:
                continue
            seen.add(fn.start)
            out.append((fn.start, r.at, "got" if got else r.kind, more))
        out.sort(key=lambda u: (u[0] not in self.targets, self.img.bounds(u[0])[1] - u[0]))
        return out[:MOST_USES]

    def around(self, start):
        """[(how many functions on, its start)]: the fewest neighbours that tell this copy from the others."""
        i, left = self.nth.get(start), None
        if i is None:
            return []
        left = [self.nth[c] for c in self.m.candidates(self.img, self.img.function(start)) if c in self.nth]
        out = []
        for d in (x for k in range(1, MOST_NEAR + 1) for x in (-k, k)):
            if not 0 <= i + d < len(self.order):
                continue
            there = int(self.order[i + d])
            same = set(self.m.candidates(self.img, self.img.function(there)))
            now = [c for c in left if 0 <= c + d < len(self.order) and int(self.order[c + d]) in same]
            if len(now) < len(left) or len(out) < 2:  # two at least: a small function may be there once by chance
                left = now
                out.append((d, there))
            if len(left) == 1 and len(out) > 1:
                return out
        return []

    def bytes(self, addr, raw):
        """Can it be found by its bytes? Of a number (up to 8 bytes) any copy will do, anything else must be there once.
        find.c steps by the address's own alignment."""
        section = self.img.section_of(addr)
        if section.name not in (".text", ".rodata", ".rdata", "__TEXT,__const") or not 4 <= len(raw) <= 16:
            return False
        if section.code and (addr % 16 or len(raw) < 8 or self.img.arm):
            return False
        if section.code or len(raw) > 8:
            step = min(addr & -addr, 16)
            there = self.img.find_bytes(raw, code=section.code, limit=10000)
            if [a for a in there if a % step == 0 and self.img.section_of(a) is section] != [addr]:
                return False
        self.things[addr] = (0, [], raw)
        return True

    def build(self):
        starts = set()
        for a, names in self.code.items():
            b = self.img.bounds(a)
            if b is None or self.img.index(b[0]) is None:
                self.lost.append((a, names))
            else:
                starts.add(b[0])
        self.targets = starts
        hard = [s for s in starts if not self.alone(s)]
        self.m.need_sites([*hard, *self.data, *(a - 8 for a in self.data)])
        self.things = {}  # address -> (how far after what is used, uses, bytes)
        for s in sorted(hard):
            self.uses[s] = self.users(s)
            if len(self.uses[s]) < 2:
                self.near[s] = self.around(s)
            if not self.uses[s] and not self.near[s]:
                self.uses[s] = self.users(s, copies=True)
            if not self.uses[s] and not self.near[s]:
                fn = self.img.function(s)
                if fn.refs or s + len(fn.code) in self.code or not self.bytes(s, fn.code):
                    names = {n for a, some in self.code.items() if self.img.bounds(a)[0] == s for n in some}
                    self.lost.append((s, names))
                starts.discard(s)
        for a, names in sorted(self.data.items()):
            for back in (0, 8):
                if uses := self.users(a - back):
                    self.things[a] = (back, uses, b"")
                    break
            else:
                if not self.bytes(a, self.img.read(a, self.sizes.get(a, 0))):
                    self.lost.append((a, names))
        # and a second opinion on those that are there once
        once = [s for s in starts if self.alone(s)]
        self.m.need_sites(once)
        for s in once:
            self.uses[s] = [u for u in self.users(s) if u[0] != s][:1]
        extra = {u[0] for uses in self.uses.values() for u in uses}
        extra |= {u[0] for _, uses, _ in self.things.values() for u in uses}
        # a copy that uses something needs its neighbours
        for s in extra - starts:
            if not self.alone(s):
                self.near[s] = self.around(s)
        extra |= {a for near in self.near.values() for _, a in near}
        self.all = sorted(starts | extra)

    # the header

    def fields(self, fn):
        """The places in the code that hold addresses, as steps of 4 bytes (arm64) or 1."""
        if self.img.arm:
            words = struct.unpack(f"<{len(fn.mask) // 4}I", fn.mask[: len(fn.mask) & ~3])
            at = [k for k, w in enumerate(words) if w != 0xFFFFFFFF]
        else:
            at, k = [], fn.mask.find(0)
            while k >= 0:
                at.append(k)
                k = fn.mask.find(0, k + 4)
        out, last = bytearray(), 0
        for a in at:
            step, last = a - last, a
            out += b"\xff" * (step // 255) + bytes([step % 255])
        return bytes(out)

    def text(self, name="FIND"):
        low = LOW[self.img.os]
        number = {s: i for i, s in enumerate(self.all, 1)}  # row 0 of each list is empty
        prints, uses, near, blob, things, fixes = [], [], [], bytearray(), [], []

        def add_uses(found):
            first = len(uses) + 1
            for start, at, kind, more in found:
                uses.append(f"{{{number[start]}, {KINDS[kind]}, {more}, {at:#x}}}")
            return first, len(found)

        for s in self.all:
            fn = self.img.function(s)
            fixed = bytes(x & y for x, y in zip(fn.code, fn.mask, strict=True))
            f = self.fields(fn)
            a, n = add_uses(self.uses.get(s, ()))
            around = self.near.get(s, ())
            row = [f"{s - low:#x}", f"{len(fn.code):#x}", str(len(blob)), str(len(f)), str(a), str(len(near) + 1)]
            row += [str(n), str(len(around)), str(int(self.alone(s)))]
            row += [f"0x{int.from_bytes(fixed[:8].ljust(8, bytes(1)), 'little'):016x}", f"0x{fnv1a(fixed):016x}"]
            prints.append("{" + ", ".join(row) + "}")
            near += [f"{{{number[t]}, {d}}}" for d, t in around]
            blob += f
        for a, (back, found, raw) in sorted(self.things.items()):
            first, n = add_uses(found)
            row = f"{a - low:#x}, {first}, {n}, {back}, {int(self.img.is_code(a))}, {len(raw)}"
            things.append(f"{{{row}, {{{', '.join(f'0x{x:02x}' for x in raw) or 0}}}}}")
        for at, some in sorted(self.fixes.items()):
            fixes += [f"{{{at - low:#x}, {off}, {more}, {to and to - low:#x}}}" for off, more, to in some]

        def rows(kind, what, items):
            return (
                f"static const struct {kind} {name}_{what}[] = {{\n    {{0}},\n"
                + "".join(f"    {x},\n" for x in items)
                + "};\n"
            )

        hexes = [", ".join(f"0x{x:02x}" for x in blob[i : i + 24]) for i in range(0, len(blob), 24)]
        body = (
            rows("print", "PRINTS", prints)
            + rows("use", "USES", uses)
            + rows("near", "NEAR", near)
            + rows("thing", "THINGS", things)
            + rows("fix", "FIXES", fixes)
            + f"static const uint8_t {name}_FIELDS[] = {{\n"
            + "".join(f"    {h},\n" for h in hexes)
            + "};\n"
        )
        return (
            "// SPDX-License-Identifier: GPL-3.0-or-later\n"
            "// Written by tools/re/prints.py: what core/find.c finds oncord's places in a new Phoenix with.\n"
            "// clang-format off\n"
            f'#define {name}_BASE "{self.version}"   // the build in the tables that these are from\n'
            + (f"#define FIND_LOW {low:#x}ull\n" if name == "FIND" else "")
            + f"#define {name}_ID 0x{fnv1a(body.encode()):016x}ull\n"
            + body
        )


def newest(root, os_name):
    from tables import PAGE_FILE

    text = (Path(root) / PAGE_FILE[os_name]).read_text(encoding="utf-8")
    text = text[(at := text.index(" BUILDS[]")) : text.index("\n};", at)]
    return max(re.findall(r'\{"(\d+(?:\.\d+)+)"', text), key=lambda v: [int(x) for x in v.split(".")])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("program")
    p.add_argument("--check", action="store_true")
    p.add_argument("--root", default=HERE.parent.parent, type=Path)
    a = p.parse_args()
    from port import known_version

    img = Binary(a.program)
    version = known_version(a.root, img)
    canary = version is not None and version == other_version(a.root, img.os)
    if not canary and version != newest(a.root, img.os):
        raise SystemExit(f"{a.program} is neither the newest build in the tables nor the one in {OTHER_FILE}")
    prints = Prints(img, a.root, version)
    file = a.root / (CANARY if canary else FILES)[img.os]
    text = prints.text("OTHER" if canary else "FIND")
    for addr, names in prints.lost:
        print(f"no print for {addr:#x}: {', '.join(sorted(names))} won't come back by itself")
    print(f"{img.os} {version}: {len(prints.all)} functions, {len(prints.things)} data, {len(text) // 1024} KB of text")
    if a.check:
        if not file.exists() or file.read_text(encoding="utf-8") != text:
            raise SystemExit(f"{file} is old: run this without --check")
    else:
        file.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
