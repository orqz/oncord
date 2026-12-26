# SPDX-License-Identifier: GPL-3.0-or-later
"""The ways to prove what became of a number that a plugin knows about Phoenix's structs (see plugins.py).

Each returns (the number in the new build, why) or (None, why not). A number that one place in changed code names isn't
proven: two have to agree, or the code around that place has to be as it was.
"""

import re
from collections import Counter, defaultdict, namedtuple
from itertools import takewhile

from structs import AHEAD, LARGEST, PROOFS, REGISTER, called_next, kept, lined_up, reads_second, tokens
from track import PLACE, Track, full, number

HEX = re.compile(r"-?\b0x[0-9a-f]+\b")
KEPT = 0.95  # so much of a function has to be in one piece for a single place in it to be a proof
ALIKE = 5  # instructions in a row that do the same
COLOURS = 4  # places that have to hand a colour on, and all have to agree

# How a number is proven, one of these:
#   ("FN", "FN2")     the functions it comes from, all of them the same code as before, with the number in it
#   "struct"          an offset into one of STRUCTS
#   At("FN", ahead)   the operand that says number + ahead in that row's code
#   Room("struct")    a buffer for one: nothing that uses it goes further
#   Beside(offset)    an offset into the same struct as that one, which didn't move
#   ICON_SIZES        a number of ICON_RENDER's list of sizes
#   TOKEN, COLOUR     an offset into the theme's style: by the token's name, or by what Phoenix does with the colour
At = namedtuple("At", "row ahead", defaults=[0])
Room = namedtuple("Room", "struct")
Beside = namedtuple("Beside", "offset")
TOKEN, COLOUR, ICON_SIZES = object(), object(), object()


def around(ins, at):
    """An instruction without registers, with its offsets as distances from `at`, as far as they are near it."""

    def one(m):
        n = int(m[0], 0)
        return f"struct{n - at:+}" if abs(n - at) < 0x100 else "n"

    return ins.name + " " + REGISTER.sub("r", HEX.sub(one, ins.ops))


class Proofs:
    """Needs what Plugins sets up: the programs, the matcher, the rows and where they are now."""

    def number(self, how, usual):
        if isinstance(how, str):
            return self.offset(self.struct(how), usual)
        if isinstance(how, At):
            return self.said_at(how, usual)
        if isinstance(how, Room):
            return self.room(how, usual)
        if isinstance(how, Beside):
            return self.beside(how, usual)
        for kind, check in ((ICON_SIZES, self.icon_sizes), (TOKEN, self.token), (COLOUR, self.colour)):
            if how is kind:
                return check(usual)
        fns = [f for f in how if f in self.rows]
        other = [f for f in fns if not self.same(f)]
        if other or not fns:
            return None, f"{', '.join(other or how)} changed"
        if usual >= 0x10 and not any(self.says(f, usual) for f in fns):
            return None, f"none of {', '.join(fns)} has it in its code"
        return usual, "the same code"

    def same(self, name):
        """Is a function, or the few bytes a row checks, the same code as before?"""
        addr, size = self.rows[name]
        whole = self.old.index(addr) is not None
        there = self.place(addr, 0 if whole else size).addr
        if there is None:
            return False
        return self.same_code(addr, there) if whole else self.old.read(addr, size) == self.new.read(there, size)

    def same_code(self, was, now):
        i, j, g = self.old.index(was), self.new.index(now), self.m.graph
        if i is None or j is None:
            return False
        a, b = self.old.function(was).ins, self.new.function(now).ins
        return g.a.hash[i] == g.b.hash[j] or [(x.name, x.ops) for x in a] == [(x.name, x.ops) for x in b]

    def says(self, name, n):
        """Does its code name the number, or the code of a function that it hands the work to?"""
        addr, size = self.rows[name]
        # a pair of words is named by its first, a list's length by its last, and a big number by its bits
        words = {n, n - 8, n - 1, n - (1 << 64)} | ({n >> 4, n & 0xFFFF, n >> 48} if self.old.arm else set())

        def in_code(fn):
            return any(int(x, 0) in words for i in fn.ins for x in HEX.findall(i.ops))

        if self.old.index(addr) is None:
            return in_code(self.old.function(addr, addr + size))
        fn, now = self.old.function(addr), self.new.function(self.place(addr).addr)
        called = zip(
            (self.old.resolve(r.target) for r in fn.refs), (self.new.resolve(r.target) for r in now.refs), strict=False
        )
        return in_code(fn) or any(self.same_code(a, b) and in_code(self.old.function(a)) for a, b in called)

    def room(self, how, usual):
        s = self.struct(how.struct)
        most = max((x for fn in s.takes if s.seen.get(fn) for x in s.seen[fn][2]), default=usual)
        return (usual, "more than Phoenix uses") if most < usual else (None, f"Phoenix uses {most:#x} of it")

    def offset(self, struct, usual):
        """As Struct.prove. One place is enough in code that's still in one piece, or if the fields that Phoenix uses
        on both sides of it moved as far, which is also enough for one in a gap of 16 bytes."""
        got, why = struct.prove(usual)
        votes = struct.votes(usual)
        if got is not None or len(votes) > 1:
            return got, why
        far = {}  # the others that one place or more agree on: how far they moved
        for x in {x for seen in struct.seen.values() if seen for x in seen[1]} - {usual}:
            if len(v := struct.votes(x)) == 1:
                far[x] = next(iter(v)) - x
        sides = max((x for x in far if x < usual), default=None), min((x for x in far if x > usual), default=None)
        if None in sides or len({far[x] for x in sides}) > 1:
            sides = None
        if not votes:
            if sides and sides[1] - sides[0] <= 0x10:
                return usual + far[sides[0]], f"{sides[0]:#x} and {sides[1]:#x}, on both sides of it, moved as far"
            return got, why
        ((there, places),) = votes.items()
        if any(self.whole(self.old.bounds(p)[0]) for p in places):
            return there, f"{there:#x} in a function that's still in one piece"
        if sides and far[sides[0]] == there - usual:
            return there, f"{there:#x}, as far from {sides[0]:#x} and {sides[1]:#x} as before"
        return got, why

    def whole(self, fn, much=KEPT):
        if fn not in self.kept:
            there = self.place(fn).addr
            now = there is not None and self.new.index(there) is not None
            a = Track(self.old, self.old.function(fn))
            b = now and Track(self.new, self.new.function(there))
            self.kept[fn] = kept(a, b, 8 if len(a.fn.ins) >= 60 else 4) if b else 0
        return self.kept[fn] >= much

    def became(self, fn):
        i = self.old.index(fn)
        return None if i is None or self.old.ends[i] - fn > LARGEST else self.m.function(fn).addr

    def beside(self, how, usual):
        """Votes from code that uses both offsets with the same register."""
        said = Counter()
        both = set(self.old.functions_with(usual)) & set(self.old.functions_with(how.offset))
        for fn in sorted(both):
            if said.total() >= 40:
                break
            f = self.old.function(fn)
            uses = [k for k, r in self.places_of(f, usual) if r in {q for _, q in self.places_of(f, how.offset)}]
            there = self.became(fn) if uses else None
            if there is None:
                continue
            g = self.new.function(there)
            pairs = lined_up(Track(self.old, f), Track(self.new, g))
            for k in uses:
                m = PLACE.search(g.ins[pairs[k]].ops) if k in pairs else None
                if m and full(m[1]) in {q for _, q in self.places_of(g, how.offset)}:
                    said[number(m[3]) if m[3] else 0] += 1
        there, n = said.most_common(1)[0] if said else (None, 0)
        if n < PROOFS or n < AHEAD * (said.total() - n):
            return None, f"code that uses it with {how.offset:#x} says {dict(said)}"
        return there, f"used with {how.offset:#x} in {n} places"

    @staticmethod
    def places_of(fn, offset):
        """[(instruction, register)] that use this offset of something that isn't the stack."""
        out = []
        for k, i in enumerate(fn.ins):
            m = PLACE.search(i.ops)
            if m and m[3] and number(m[3]) == offset and full(m[1]) not in ("rsp", "sp"):
                out.append((k, full(m[1])))
        return out

    def icon_sizes(self, usual):
        """The sizes that ICON_RENDER picks from first, the same numbers in the same order."""
        a = self.rows["ICON_RENDER"][0]
        lists = []
        for img, at in ((self.old, a), (self.new, self.place(a).addr)):
            f = img.function(at)
            floats = [i.off for i in f.ins[:60] if i.name in ("movss", "ldr")]
            refs = [r for r in f.refs if any(off <= r.at < off + 9 for off in floats)]
            lists.append([img.read(img.resolve(r.target), 4) for r in refs])
        same = lists[0] == lists[1] and len(lists[0]) > usual
        return (usual, "the same list of sizes") if same else (None, f"the list of sizes changed: {lists}")

    def written(self, addr, size, usual, other):
        """The place of a few instructions whose function is another one now: the only ones in the program that do the
        same things to a struct in the same order, around `other` instead of around `usual`. (address, size) or None."""
        found = []
        for img, at in ((self.old, usual), (self.new, other)):
            runs = []
            for fn in img.functions_with(at) if at < 0x10000 else ():
                f = img.function(fn)
                runs.append((f, [around(i, at) for i in f.ins]))
            found.append(runs)
        f, was = next(((f, x) for f, x in found[0] if f.start <= addr < f.start + f.ins[-1].off + 1), (None, None))
        if f is None or addr - f.start not in f.at:
            return None
        first, end = f.at[addr - f.start], f.at.get(addr - f.start + size)
        piece = was[first:end]
        places = [
            [(g, x, k) for g, x in runs for k in range(len(x)) if x[k : k + len(piece)] == piece] for runs in found
        ]
        if [len(p) for p in places] != [1, 1] or not any("struct" in x for x in piece):
            return None
        ((g, now, k),) = places[1]
        more = sum(1 for _ in takewhile(lambda n: was[first - n] == now[k - n], range(1, min(first, k) + 1)))
        more += sum(1 for _ in takewhile(lambda z: z[0] == z[1], zip(was[end:], now[k + len(piece) :], strict=False)))
        if len(piece) + more < ALIKE:
            return None
        last = g.ins[k + len(piece) - 1]
        start = g.start + g.ins[k].off
        return start, g.start + last.off + last.size - start

    def said_at(self, how, usual):
        """What the operand that names it in that row's code names now."""
        if how.row not in self.rows:
            return None, f"{how.row} isn't known"
        addr, size = self.rows[how.row]
        part = self.old.index(addr) is None
        there = self.place(addr, size if part else 0).addr
        if there is None:
            return None, f"{how.row} is gone"
        a = self.old.function(addr, addr + size if part else None)
        b = self.new.function(there, there + self.sizes.get(addr, size) if part else None)
        a, b = Track(self.old, a), Track(self.new, b)
        if tokens(a) == tokens(b):
            pairs = {k: k for k in range(len(a.fn.ins))}
        elif not part and self.whole(addr, 0.9):
            pairs = lined_up(a, b)
        else:
            return None, f"{how.row} changed"
        n, said = usual + how.ahead, set()
        for k, j in pairs.items():
            was, now = ([int(x, 0) for x in HEX.findall(t.fn.ins[i].ops)] for t, i in ((a, k), (b, j)))
            for x, y in zip(was, now, strict=False):
                if x == n or x == n - (1 << 64):
                    said.add(y % (1 << 64) if x < 0 else y)
                elif self.old.arm and n >> 48 and x == n & 0xFFFF:
                    said.add(n - x + y)
        if len(said) != 1:
            return None, f"{how.row} says {', '.join(map(hex, said)) or 'nothing'}"
        return said.pop() - how.ahead, f"{how.row}'s own code says it"

    def tokens(self, img, addr):
        out = []
        for k in range(2000):
            p, n = img.pointer(addr + 16 * k), int.from_bytes(img.read(addr + 16 * k + 8, 8), "little")
            if p is None or not 0 < n <= 200:
                break
            out.append(img.read(p, n))
        return out

    def names_now(self, was):
        """Where the names of the colour tokens are: the list that has them, beginning with the same one. Copies of it are as good."""
        names = self.tokens(self.old, was)
        lists = {s for a in self.new.find_bytes(names[0]) for s in self.new.slots_of(a)}
        lists = [s for s in lists if len(set(names) - set(self.tokens(self.new, s))) < len(names) // 20]
        same = {tuple(self.tokens(self.new, s)) for s in lists}
        return min(lists) if len(same) == 1 else None

    def token(self, usual):
        """A colour of the palette: its token's name says where it is."""
        was = self.o.was["token_names"]
        there = self.place(was).addr
        if there is None:
            return None, "the colour tokens' names aren't found"
        old, new = self.tokens(self.old, was), self.tokens(self.new, there)
        name = old[usual // 4] if usual // 4 < len(old) else None
        if new.count(name) != 1:
            return None, "that colour token is gone"
        return 4 * new.index(name), f"the token {name.decode()}"

    def colour(self, usual):
        """A colour behind the palette: Phoenix reads it to hand it to a function, as the second argument."""
        said = defaultdict(Counter)
        for fn in self.old.functions_with(usual):
            a = Track(self.old, self.old.function(fn))
            reads = [k for k in range(len(a.fn.ins)) if reads_second(a, k) == usual]
            there = self.became(fn) if reads else None
            if there is None:
                continue
            b = Track(self.new, self.new.function(there))
            pairs = lined_up(a, b)
            for k in reads:
                now = pairs.get(k) and reads_second(b, pairs[k])
                if now is not None and (to := called_next(a, k)) is not None:
                    said[to][now] += 1
        votes = [c for c in said.values() if c.total() >= COLOURS]
        if len(votes) != 1 or len(votes[0]) != 1:
            return None, f"what it's handed to doesn't agree: {[dict(c) for c in said.values()]}"
        ((there, n),) = votes[0].items()
        return there, f"handed to the same function in {n} places"
