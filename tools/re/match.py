# SPDX-License-Identifier: GPL-3.0-or-later
"""Finds the functions and data of one Phoenix build in another (see port.py).

A function is EXACT when its code, apart from the addresses in it, is in both programs exactly once. Otherwise other
evidence has to name one function, and nothing may speak against it:

    callers      functions that are EXACT call (or load) it at the same place
    neighbours   the functions before and after it are EXACT and as many functions apart as before
    pointers     the entries around it in a table of pointers (a vtable) are EXACT
    targets      among copies of the same code, the only one that uses the same functions and data
    text         the only function that uses a text only it used before
    start        its first bytes are in both programs exactly once

What evidence can't settle is NOT_FOUND, with the nearest candidates.
"""

import difflib
import re
from collections import Counter, namedtuple

import numpy as np
from graph import Graph, shape

EXACT, EVIDENCE, NOT_FOUND = "exact", "evidence", "not found"
SMALL = 24  # a function with fewer fixed bytes than this is no proof by itself
MOST_SITES = 60  # of the places that use something, look at so many
MOST_CALLERS = 8  # and count so many that are EXACT
MOST_BETWEEN = 80  # how far away an EXACT neighbour may be
ALIKE = 0.6  # how much of a changed function's code must be the same
VERY_ALIKE = 0.9  # the same, when only one kind of evidence names it

Place = namedtuple("Place", "kind addr why notes changed near", defaults=(None, "", (), False, ()))
# kind: see above; addr: the new address; why: the evidence; notes: what a person should look at; changed: its
# code isn't the same; near: candidates as (address, reason)


class Changes:
    """Old and new code of one function side by side."""

    def __init__(self, old, new):
        a, b = [shape(i) for i in old.ins], [shape(i) for i in new.ins]
        self.pairs = {}  # number of an old instruction -> its new one
        head = 0
        while head < min(len(a), len(b)) and a[head] == b[head]:
            head += 1
        tail = 0
        while tail < min(len(a), len(b)) - head and a[-1 - tail] == b[-1 - tail]:
            tail += 1
        blocks = [(0, 0, head), (len(a) - tail, len(b) - tail, tail)]
        x, y = a[head : len(a) - tail], b[head : len(b) - tail]
        if x and y:
            s = difflib.SequenceMatcher(None, x, y, autojunk=len(x) * len(y) > 4_000_000)
            blocks += [(i + head, j + head, n) for i, j, n in s.get_matching_blocks()]
        self.block = {}
        for i, j, n in blocks:
            for k in range(n):
                self.pairs[i + k] = j + k
                self.block[i + k] = (k, n - k - 1)
        self.old, self.new = old, new
        self.alike = 2 * len(self.pairs) / max(1, len(a) + len(b))

    def place(self, off):
        """Where the instruction at `off` went, if the code around it stayed as it was."""
        k = self.old.at.get(off)
        if k is None or k not in self.pairs:
            return None
        before, after = self.block[k]
        first, last = k - before, k + after
        if (before < 3 and first > 0) or (after < 3 and last < len(self.old.ins) - 1):
            return None
        return self.new.ins[self.pairs[k]].off

    def offsets(self):
        """Offsets into structs that differ: [(old, new or None)]. The stack's are left out."""
        out = Counter()
        gone, come = Counter(), Counter()
        for i in self.old.ins:
            gone.update(self.memory(i))
        for i in self.new.ins:
            come.update(self.memory(i))
        for i, j in self.pairs.items():
            for x, y in zip(self.memory(self.old.ins[i]), self.memory(self.new.ins[j]), strict=False):
                if x != y:
                    out[(x, y)] += 1
        known = {x for x, _ in out}
        for x in gone:
            if x not in come and x not in known and x:
                out[(x, None)] += 1
        return [k for k, _ in out.most_common()]

    @staticmethod
    def memory(i):
        out = []
        for inside in re.findall(r"\[([^\]]*)\]", i.ops):
            if re.search(r"\b(rsp|rbp|sp|x29)\b", inside) or "@" in inside:
                continue
            m = re.search(r"([+-]) (0x[0-9a-f]+|\d+)$", inside) or re.search(r"(, )#(-?0x[0-9a-f]+|-?\d+)$", inside)
            out.append(int(m.group(2), 0) * (-1 if m.group(1) == "-" else 1) if m else 0)
        return out


class Matcher:
    def __init__(self, old, new):
        self.old, self.new = old, new
        self._found = {}  # old start -> Place
        self._quick = {}
        self._anchors = {}
        self._sites = {}  # old address -> places in the old code that refer to it
        self._new_sites = {}
        self._changes = {}
        self._alike = {}
        self._graph = None

    def same(self, img, fn, starts):
        """Those of `starts` in img where fn's code is, apart from the addresses in it."""
        starts = np.asarray(starts, dtype=np.int64)
        code, mask = np.frombuffer(fn.code, np.uint8), np.frombuffer(fn.mask, np.uint8)
        want = code & mask
        spans, size = [], 16
        at = 0
        while at < len(code):
            spans.append((at, min(len(code), at + size)))
            at, size = at + size, size * 4
        offs = [img.offset(int(s), len(code)) for s in starts] if len(starts) < 64 else None
        if offs is None:  # they're all in the code, which is one piece
            s = img.section_of(int(starts[0]))
            inside = (starts >= s.va) & (starts + len(code) <= s.va + s.filesz)
            starts = starts[inside]
            offs = starts - s.va + s.off
        else:
            starts = starts[[o is not None for o in offs]]
            offs = np.array([o for o in offs if o is not None], dtype=np.int64)
        for a, b in spans:
            if not len(starts):
                break
            got = img.u8[offs[:, None] + np.arange(a, b)] & mask[a:b]
            keep = (got == want[a:b]).all(axis=1)
            starts, offs = starts[keep], offs[keep]
        return [int(s) for s in starts if self.places_fit(img, fn, int(s))]

    def places_fit(self, img, fn, start):
        """Do the addresses in the code at `start` lead to the same sections as fn's?"""
        for r in fn.refs:
            a, b = self.old.section_of(r.target), img.section_of(img.target(start, r) or 0)
            if (a and a.name) != (b and b.name):
                return False
            if r.kind == "lo12" and not r.extra[2] and self.alike(r.target, img, img.target(start, r)) is False:
                return False  # maybe no address at all, so it may not differ
        return True

    def candidates(self, img, fn):
        return self.same(img, fn, img.same_size(len(fn.code)))

    def quick(self, start):
        """The new start of the old function there if it's EXACT and big enough to be sure, else None."""
        if start not in self._quick:
            self._quick[start] = None
            fn = self.old.function(start)
            if fn.fixed >= SMALL:
                got = self.candidates(self.new, fn)
                if len(got) == 1 and len(self.candidates(self.old, fn)) == 1 and not self.doubt(fn, got[0]):
                    self._quick[start] = got[0]
        return self._quick[start]

    def alike(self, a, img, b, depth=3):
        """Is what's at old address a also at b in img? None when that can't be told. Follows code `depth`
        calls deep."""
        key = (a, img is self.new, b, depth)
        if key not in self._alike:
            self._alike[key] = self._compare(a, img, b, depth)
        return self._alike[key]

    def _compare(self, a, img, b, depth):
        a, b = self.old.resolve(a), img.resolve(b)
        if img is self.old and a == b:
            return True
        code = self.old.is_code(a)
        if code != img.is_code(b):
            return False
        if code:
            if self.old.index(a) is None or img.index(b) is None:
                return None
            fn = self.old.function(a)
            if not self.same(img, fn, [b]):
                return False
            return depth <= 1 or all(
                self.alike(x.target, img, img.target(b, x), depth - 1) is not False for x in fn.refs[:60]
            )
        for k in range(0, 32, 8):
            p, q = self.old.pointer(a + k), img.pointer(b + k)
            if (p is None) != (q is None):
                return False
            if p is not None:
                x, y = self.old.is_code(p), img.is_code(q)
                if x != y:
                    return False
                if not x and self.old.read(p, 8) != img.read(q, 8):
                    return False
                if x and self.old.index(p) is not None and not self.same(img, self.old.function(p), [q]):
                    return None
                continue
            x, y = self.old.read(a + k, 8), img.read(b + k, 8)
            if x != y:
                return False if k == 0 and x[:4] != y[:4] else (True if k >= 16 else None)
        return True

    def doubt(self, fn, start):
        """The same code, but more of the texts and data it uses differ than agree."""
        refs = [r for r in fn.refs if not self.old.is_code(r.target)]
        says = Counter(self.alike(r.target, self.new, self.new.target(start, r), 1) for r in refs)
        return says[False] > says[True]

    # evidence: each returns the new address it names (or None) and how, in words

    def by_targets(self, fn, there):
        """Of the copies `there` of fn's code, the only one that uses the same things."""
        twins = [t for t in self.candidates(self.old, fn) if t != fn.start]
        telling = list(range(len(fn.refs)))
        if twins:
            says = [[self.alike(r.target, self.old, self.old.target(t, r)) for r in fn.refs] for t in twins]
            if any(all(v is not False for v in row) for row in says):
                return None, ""  # an old copy that differs in nothing
            telling = [k for k in telling if any(row[k] is False for row in says)]
        good = []
        for c in there:
            says = [self.alike(fn.refs[k].target, self.new, self.new.target(c, fn.refs[k])) for k in telling]
            if telling and all(v is True for v in says):
                good.append(c)
            elif not any(v is False for v in says):
                return None, ""
        if len(good) != 1:
            return None, ""
        return good[
            0
        ], f"the only one of {max(len(there), len(twins) + 1)} copies that uses the same functions and data"

    def need_sites(self, addrs):
        """Looks up where the old code uses these addresses, from the graph's index."""
        for a in addrs:
            if a not in self._sites:
                self._sites[a] = self.graph.a.sites(a)

    @staticmethod
    def held(img, slot):
        """What a GOT slot holds; any other address as it is."""
        s = img.section_of(slot)
        return img.pointer(slot) or slot if s and s.name.endswith("got") else slot

    def users(self, addr):
        """(old function, its Ref) for the places that use addr, small functions first."""
        self.need_sites([addr])
        by_fn = {}
        for site in self._sites[addr][: MOST_SITES * 20]:
            b = self.old.bounds(site)
            if b:
                by_fn.setdefault(b, []).append(site)
        for (s, e), sites in sorted(by_fn.items(), key=lambda x: x[0][1] - x[0][0])[:MOST_SITES]:
            fn = self.old.function(s, e)
            for r in fn.refs:
                if s + r.at in sites and addr in (r.target, self.held(self.old, r.target)):
                    yield fn, r

    def by_users(self, addr):
        """What the unchanged functions that used addr use now."""
        votes, seen = Counter(), set()
        for fn, r in self.users(addr):
            if fn.start == addr or fn.start in seen:
                continue
            at = self.anchor(fn.start)
            if at is None and fn.start in self._found and self._found[fn.start].changed:
                changes = self.changes(fn.start)
                off = changes.place(fn.ins[r.ins].off)
                now = changes.new
                ref = next((x for x in now.refs if off is not None and now.ins[x.ins].off == off), None)
                target = ref and ref.target
            elif at is None:
                continue
            else:
                target = self.new.target(at, r)
            if target is None:
                continue
            seen.add(fn.start)
            votes[self.held(self.new, target)] += 1
            if len(seen) >= MOST_CALLERS:
                break
        if len(votes) != 1:
            return None, "", list(votes)
        ((g, n),) = votes.items()
        return g, f"used at the same place by {n} unchanged function{'s' * (n > 1)}", [g]

    def anchor(self, start):
        """The new start of an unchanged old function, by what can be told without searching the code for
        its users."""
        if self.old.index(start) is None:
            return None
        there = self.quick(start)
        if there is None and start in self._found:
            p = self._found[start]
            return p.addr if not p.changed else None
        if there is None:
            if start not in self._anchors:
                self._anchors[start] = None
                fn = self.old.function(start)
                copies = self.candidates(self.new, fn)
                if copies:
                    named = {
                        g
                        for g, _ in (
                            self.by_neighbours(start, copies),
                            self.by_pointers(start),
                            self.by_targets(fn, copies),
                        )
                        if g
                    }
                    if len(named) == 1 and self.fits_best(fn, copies, *named):
                        self._anchors[start] = named.pop()
            there = self._anchors[start]
        return there

    def fits_best(self, fn, copies, goal, sure=False):
        """Is goal one of the copies, and does no other copy use more of what fn used? If another fits as
        well with other things, that's enough only when sure."""
        if goal not in copies:
            return False
        targets = [(r, self.new.resolve(self.new.target(goal, r))) for r in fn.refs]
        fits = [self.alike(r.target, self.new, t) is not False for r, t in targets]
        if all(fits):
            return True
        for c in copies[:MOST_SITES]:
            here = there = other = 0
            for (r, t), fit in zip(targets, fits, strict=True):
                u = self.new.resolve(self.new.target(c, r))
                if c == goal or u == t:
                    continue
                also = self.alike(r.target, self.new, u) is not False
                here += fit and not also
                there += also and not fit
                other += not also and not fit
            if there and there >= here or other and not here and not sure:
                return False
        return True

    def by_neighbours(self, start, copies=()):
        """The function as far from the same EXACT ones, on both sides. If it has copies, or those are far
        away, every function between them must have stayed too: one more here and one less there would
        shift them."""
        i, sides = self.old.index(start), []
        for way in (-1, 1):
            for k in range(1, MOST_BETWEEN):
                j = i + way * k
                if not 0 <= j < len(self.old.starts):
                    break
                there = self.quick(int(self.old.starts[j]))
                if there is not None:
                    sides.append((k, self.new.index(there) - way * k))
                    break
        if len(sides) != 2 or sides[0][1] != sides[1][1]:
            return None, ""
        goal = sides[0][1]
        if copies or max(sides)[0] > 4:
            for k in range(1 - sides[0][0], sides[1][0]):
                fn = self.old.function(int(self.old.starts[i + k]))
                there = int(self.new.starts[goal + k])
                if (k or copies) and not (self.same(self.new, fn, [there]) and self.uses_same(fn, there)):
                    return None, ""
        return int(self.new.starts[goal]), "between the same two unchanged functions"

    def uses_same(self, fn, there):
        return all(self.alike(r.target, self.new, self.new.target(there, r)) is not False for r in fn.refs)

    def by_pointers(self, addr):
        """The entry at the same place among the same entries of a pointer table."""
        votes = set()
        slots = [s for s in self.old.slots_of(addr) if not self.old.section_of(s).name.endswith("got")]
        for slot in slots[:4]:
            for step in (-8, 8, -16, 16, -24, 24, -32, 32):
                other = self.old.pointer(slot + step)
                if other is None or self.old.index(other) is None or len(self.old.slots_of(other)) != 1:
                    continue
                there = self.quick(other)
                held = self.new.slots_of(there) if there is not None else []
                if len(held) == 1:
                    votes.add(self.new.pointer(held[0] - step))
        votes.discard(None)
        if len(votes) != 1:
            return None, ""
        return votes.pop(), "its entry in a table of pointers, beside unchanged ones"

    def texts(self, fn):
        out = []
        for r in fn.refs:
            if self.old.is_code(r.target) or self.old.pointer(r.target) is not None:
                continue
            text = re.match(rb"[\x20-\x7e]{12,48}", self.old.read(r.target, 48))
            if text:
                out.append((r.target, text.group()))
        return out

    def by_texts(self, fn):
        votes = set()
        for addr, text in self.texts(fn)[:12]:
            users = {self.old.bounds(s) for s in self._sites.get(addr, [])}
            if users != {(fn.start, fn.start + len(fn.code))} or len(self.old.find_bytes(text, limit=2)) != 1:
                continue
            there = self.new.find_bytes(text, limit=2)
            if len(there) != 1:
                continue
            if there[0] not in self._new_sites:
                self._new_sites[there[0]] = self.graph.b.sites(there[0])
            users = {self.new.bounds(s) for s in self._new_sites[there[0]]} - {None}
            if len(users) == 1:
                votes.add(users.pop()[0])
        if len(votes) != 1:
            return None, ""
        return votes.pop(), "the only function that uses a text only it used"

    def by_start(self, fn):
        for size in (512, 256, 128, 64):
            if len(fn.code) <= size:
                continue
            cut = next((i.off for i in fn.ins if i.off >= size), len(fn.code))
            part = type(fn)(fn.start, fn.code[:cut], fn.mask[:cut], [], [])
            if part.fixed < SMALL * 2:
                return None, "", []
            got = self.same(self.new, part, self.new.starts)
            if got:
                sure = len(got) == 1 and len(self.same(self.old, part, self.old.starts)) == 1
                return (got[0] if sure else None), f"its first {cut} bytes are the only ones like that", got[:4]
        return None, "", []

    def changes(self, start):
        there = self._found[start].addr
        return self.compare(start, there)

    def compare(self, start, there):
        if (start, there) not in self._changes:
            self._changes[start, there] = Changes(self.old.function(start), self.new.function(there))
        return self._changes[start, there]

    # functions

    def prepare(self, starts):
        """Looks up in one pass what the functions that aren't EXACT will need."""
        need = []
        for s in starts:
            if self.quick(s) is None:
                need.append(s)
                need += [addr for addr, _t in self.texts(self.old.function(s))[:12]]
        self.need_sites(need)

    def by_hand(self, start, there):
        """A person found the function at `start` again, at `there`."""
        if self.old.index(start) is None or self.new.index(there) is None:
            raise SystemExit(f"{start:#x}={there:#x}: no function starts there")
        same = bool(self.same(self.new, self.old.function(start), [there]))
        self._quick[start] = None
        self._found[start] = Place(EVIDENCE, there, "found by hand", changed=not same)

    def function(self, start, again=False):
        """The Place of the old function that starts there."""
        if start not in self._found or (again and self._found[start].kind == NOT_FOUND):
            self._found[start] = self._function(start)
        return self._found[start]

    @property
    def graph(self):
        self._graph = self._graph or Graph(self.old, self.new)
        return self._graph

    def _function(self, start):
        p = self._by_code(start)
        there, how = self.graph.find(start)
        if there is None or p.addr == there:
            return p
        if p.kind != NOT_FOUND:
            if self.compare(start, there).alike == self.compare(start, p.addr).alike == 1:
                return p  # copies of the same code do the same
            near = ((p.addr, p.why), (there, how))
            return Place(NOT_FOUND, None, "its own code and its callers name two functions", near=near)
        alike = self.compare(start, there).alike
        return Place(EVIDENCE, there, how, changed=alike < 1)

    def _by_code(self, start):
        there = self.quick(start)
        if there is not None:
            return Place(EXACT, there, "the same code, once in both")
        fn = self.old.function(start)
        copies = self.candidates(self.new, fn)
        user, how_user, users = self.by_users(start)
        voters = range(int(how_user.split()[6]) if how_user else 0)
        named = [(user, how_user), self.by_neighbours(start, copies), self.by_pointers(start)]
        if copies:
            named.append(self.by_targets(fn, copies))
        else:
            first, how, starts = self.by_start(fn)
            named += [self.by_texts(fn), (first, how)]
            users = users + starts
        named = [(g, how) for g, how in named if g is not None]
        near = dict(reversed(named))
        for g in [*users, *copies][:6]:
            near.setdefault(
                g, "the same code" if g in copies else "used by a function that used it" if g in users else ""
            )
        near = tuple(near.items())
        goals = {g for g, _ in named}
        if len(goals) > 1:
            return Place(NOT_FOUND, None, "the evidence doesn't agree", near=near)
        if not goals:
            why = (
                f"{len(copies)} copies of the same code and nothing to tell them apart"
                if copies
                else "its code changed"
            )
            if len(copies) == 1:
                why = "the same code, but too little of it (or its texts differ) and nothing else to go by"
            return Place(NOT_FOUND, None, why, near=near)
        goal, how = goals.pop(), "; ".join(h for _, h in named)
        if goal in copies:
            if not self.fits_best(fn, copies, goal, sure=len(named) > 1 or len(voters) > 1):
                return Place(
                    NOT_FOUND,
                    None,
                    "another copy of the same code fits as well as the one the evidence names, or better",
                    near=near,
                )
            return Place(EVIDENCE, goal, how)
        if copies:
            return Place(
                NOT_FOUND, None, "the evidence names another function than the one with the same code", near=near
            )
        if self.new.index(goal) is None:
            return Place(NOT_FOUND, None, "the evidence names no function's start", near=near)
        changes = self.compare(start, goal)
        if changes.alike < (ALIKE if len(named) > 1 else VERY_ALIKE):
            why = f"only {changes.alike:.0%} of its code is the same"
            return Place(NOT_FOUND, None, why, near=near)
        return Place(EVIDENCE, goal, f"{how}; {changes.alike:.0%} of its code is the same", changed=True)

    def loose(self, addr, size=0x40):
        """Code with no known bounds: only its bytes, once in both programs."""
        end = addr + size
        fn = self.old.function(addr, end)
        run = max(re.finditer(rb"\xff+", fn.mask), key=lambda m: len(m.group()), default=None)
        if run is None or len(run.group()) < 8:
            return Place(NOT_FOUND, None, "in no known function")
        piece = fn.code[run.start() : run.end()]
        got = []
        for img in (self.new, self.old):
            starts = [a - run.start() for a in img.find_bytes(piece, code=True)]
            got.append(self.same(img, fn, starts) if starts else [])
        if len(got[0]) == len(got[1]) == 1 and fn.fixed >= SMALL:
            return Place(EXACT, got[0][0], "the same code, once in both")
        return Place(NOT_FOUND, None, "in no known function", near=tuple((a, "the same code") for a in got[0][:4]))

    def code(self, addr, size=1):
        """The Place of code anywhere: a function, or `size` bytes inside one."""
        b = self.old.bounds(addr)
        if b is None:
            return self.loose(addr, max(size, 0x40))
        start = b[0]
        p = self.function(start)
        if addr == start or p.kind == NOT_FOUND:
            if addr != start:
                p = p._replace(why=f"in the function at {start:#x}: {p.why}")
            return p
        off = addr - start
        if not p.changed:
            return p._replace(addr=p.addr + off)
        changes = self.changes(start)
        old, new = changes.old, changes.new
        there = changes.place(off)
        near = ((p.addr, f"the function it's in (was {start:#x})"),)
        if there is None:
            return Place(NOT_FOUND, None, "the code around it changed", near=near)
        part = [i for i in old.ins if off <= i.off < off + size]
        for i in part:
            k = old.at[i.off]
            j = changes.pairs.get(k)
            if j is None or new.ins[j].off - there != i.off - off or new.ins[j][2:] != i[2:]:
                return Place(
                    NOT_FOUND, None, "these instructions changed", near=((p.addr + there, "where they were"), *near)
                )
        return Place(EVIDENCE, p.addr + there, f"the same instructions in a function that changed ({p.why})")

    # data

    def data(self, addr, size=0):
        p = self._data(addr, size)
        if p.kind != NOT_FOUND:
            return p
        there, how = self.graph.find(addr)
        if there is None and not size:
            there, how = self.graph.find(addr - 8)  # a table's row that leaves out its first pointer
            there = there and there + 8
        if there is None or (size and self.new.read(there, size) != self.old.read(addr, size)):
            return p
        if self.old.section_of(addr).name != getattr(self.new.section_of(there), "name", None):
            return p
        return Place(EVIDENCE, there, how, ("found only by who uses it",) if size else ())

    def _data(self, addr, size=0):
        """With size, only those bytes count, so any copy that the same code uses will do."""
        want = self.old.read(addr, size) if size else b""
        plain = size and not any(self.old.pointer(a) is not None for a in range(addr - addr % 8, addr + size, 8))
        if size >= 16 and plain:
            a, b = self.old.find_bytes(want, limit=2), self.new.find_bytes(want, limit=2)
            if len(a) == len(b) == 1:
                return Place(EXACT, b[0], "the same bytes, once in both")
        g, how, votes = self.by_users(addr)
        if g is None and not votes:  # a row that leaves out the pointer data starts with
            g, how, votes = self.by_users(addr - 8)
            g, votes = g and g + 8, [v + 8 for v in votes]
        if g is None and plain and votes:
            votes = [v for v in votes if self.new.read(v, size) == want]
            g, how = (votes[0], "the same bytes, used by unchanged functions") if votes else (None, "")
        near = tuple((v, "used by a function that used it") for v in votes[:4])
        if g is not None:
            if size and plain and self.new.read(g, size) != want:
                return Place(NOT_FOUND, None, "its bytes changed", near=near)
            if self.old.section_of(addr).name != getattr(self.new.section_of(g), "name", None):
                return Place(NOT_FOUND, None, "it's in another section now", near=near)
            notes = ("what it holds changed",) if not size and self.alike(addr, self.new, g) is False else ()
            return Place(EVIDENCE, g, how, notes)
        if plain:
            # nothing uses it directly: the copy with the same bytes around it
            for more in (8, 16, 32, 64):
                around = self.old.read(addr - more, size + 2 * more)
                if around and len(self.old.find_bytes(around, limit=2)) == 1:
                    there = self.new.find_bytes(around, limit=2)
                    if len(there) == 1:
                        return Place(
                            EVIDENCE, there[0] + more, f"the same bytes, and {more} more on both sides, once in both"
                        )
            near = tuple((v, "the same bytes") for v in self.new.find_bytes(want, limit=4))
        return Place(
            NOT_FOUND, None, "no unchanged function uses it" if not votes else "its users don't agree", near=near
        )

    def slot(self, addr):
        """A GOT slot: the one that holds the same function or data."""
        held = self.old.pointer(addr)
        if held is None:
            return Place(NOT_FOUND, None, "a slot for another library's function")
        p = self.code(held) if self.old.is_code(held) else self.data(held)
        if p.kind == NOT_FOUND:
            return p
        there = [s for s in self.new.slots_of(p.addr) if self.new.section_of(s).name.endswith("got")]
        if len(there) != 1:
            return Place(NOT_FOUND, None, "no slot holds it now", near=((p.addr, "what it held"),))
        return p._replace(addr=there[0])

    def any(self, addr):
        s = self.old.section_of(addr)
        if s is None:
            return Place(NOT_FOUND, None, "not in the program")
        if s.code:
            return self.code(addr)
        return self.slot(addr) if s.name.endswith("got") else self.data(addr)
