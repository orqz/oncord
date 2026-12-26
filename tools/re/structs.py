# SPDX-License-Identifier: GPL-3.0-or-later
"""What became of an offset into one of Phoenix's structs, proven from its code (see port.py).

A struct is known by the functions that take one: [(function, argument)]. track.py follows it from there in the old and
the new code, also into the functions it's handed to and out to the ones that hand it over. Both codes are lined up, and
an instruction that used the old offset names the new one. It counts when at least two places say the same and next to
none says anything else.
"""

import difflib
import re
from collections import defaultdict

from graph import shape
from track import PLACE, Track, full, number

PROOFS = 2  # places that have to agree: in two functions, or one more
AHEAD = 20  # and so many times as many as say anything else
USERS = 60  # functions that hand the struct over: look at so many
COMMON = 1500  # what is used in more places than this is about no struct
MOST = 60  # functions that only the ones that use the struct lead to
LARGEST = 0xC000
RUN = 4  # an instruction counts inside a run of so many that stayed
PIECE = 8  # or of so many that moved


REGISTER = re.compile(r"\b(?:[re]?[abcd]x|[abcd][lh]|[re]?(?:[sd]i|bp)l?|r\d+[dwb]?|[xwvqds]\d+|xmm\d+)\b")


def tokens(t):
    """An instruction without registers and numbers, and whether it's about the struct."""
    out = []
    for k, i in enumerate(t.fn.ins):
        out.append(REGISTER.sub("r", shape(i)) + (" struct" if k in t.uses else ""))
    return out


def lined_up(a, b):
    """{instruction of the old code: the same one in the new}, only from runs that stayed."""
    x, y = tokens(a), tokens(b)
    s, out = difflib.SequenceMatcher(None, x, y, autojunk=len(x) * len(y) > 30_000_000), {}
    for i, j, n in s.get_matching_blocks():
        if n >= RUN:
            out.update((i + k, j + k) for k in range(n))
    # what the compiler moved: a run that is there once in both
    taken, one, two = set(out.values()), once(x), once(y)
    for run in one.keys() & two.keys():
        for i, j in zip(range(one[run], one[run] + PIECE), range(two[run], two[run] + PIECE), strict=True):
            if i not in out and j not in taken:
                out[i] = j
                taken.add(j)
    return out


def once(tokens):
    """{a run of PIECE instructions: where it is}, of those that are there once."""
    at, more = {}, set()
    for k in range(len(tokens) - PIECE + 1):
        run = tuple(tokens[k : k + PIECE])
        if at.setdefault(run, k) != k:
            more.add(run)
    return {run: k for run, k in at.items() if run not in more}


def kept(a, b, run=8):
    """How much of the old code is in the new one, in runs of so many instructions or more."""
    x, y = tokens(a), tokens(b)
    s = difflib.SequenceMatcher(None, x, y, autojunk=len(x) * len(y) > 30_000_000)
    return sum(n for _, _, n in s.get_matching_blocks() if n >= run) / max(len(x), 1)


class Struct:
    def __init__(self, matcher, seeds, size=0x1000, deep=2):
        """seeds: [(old function, argument)], argument 0 the first, "out" where the result goes."""
        self.m, self.g, self.size = matcher, matcher.graph, size
        self.old, self.new = matcher.old, matcher.new
        self.takes = defaultdict(set)  # old function -> its arguments that point to the struct
        self.takes_now = defaultdict(set)
        self.seen = {}  # old function -> (new one, {old offset: {(place, new offset)}})
        self.values = defaultdict(set)  # old offset -> {(place, bytes written there, the bytes the new code writes)}
        self.sets = {}  # old function -> (the bytes of the struct it sets to 1, the ones its new self does)
        self.seeds = {fn for fn, _ in seeds}
        for fn, arg in seeds:
            self.take(fn, arg)
        for _ in range(deep):
            for fn in [f for f in self.takes if f not in self.seen]:
                self.follow(fn)
        self.out()
        for fn in [f for f in self.takes if f not in self.seen][:MOST]:
            self.follow(fn)

    def common(self, fn):
        """Do so many functions use it that it can't be about one struct?"""
        return self.g.a.users(fn, COMMON) is None

    def now(self, fn):
        i = self.old.index(fn)
        if i is None or self.old.ends[i] - self.old.starts[i] > LARGEST:
            return None
        return self.became(fn)

    def became(self, fn):
        """The new address of an old function. The ones a table names are looked up in every way."""
        if fn in self.seeds:
            return self.m.function(fn).addr
        j = self.g.function(self.old.index(fn))
        return None if j is None else int(self.new.starts[j])

    def take(self, fn, arg):
        there = self.became(fn) if self.old.index(fn) is not None else None
        if there is not None:
            self.takes[fn].add(arg)
            self.takes_now[there].add(arg)

    def follow(self, fn, args=None):
        """Looks at one old function and its new self."""
        there = self.now(fn)
        if there is None:
            self.seen[fn] = None
            return
        a = Track(self.old, self.old.function(fn), self.takes.get(fn, ()), self.takes, self.size, names=True)
        b = Track(
            self.new,
            self.new.function(there),
            self.takes_now.get(there, ()),
            self.takes_now,
            self.size + 0x100,
            names=True,
        )
        pairs = lined_up(a, b)
        found, wide = defaultdict(set), defaultdict(set)
        for k, off in a.uses.items():
            j = pairs.get(k)
            if j is None or j not in b.uses:
                continue
            found[off].add((fn + a.fn.ins[k].off, b.uses[j]))
            if k in a.puts and j in b.puts:
                self.values[off].add((fn + a.fn.ins[k].off, a.puts[k], b.puts[j]))
            if k in a.puts and j in b.puts and len(a.puts[k]) == len(b.puts[j]) > 1:
                wide[off, len(a.puts[k])].add((fn + a.fn.ins[k].off, b.uses[j]))
        self.seen[fn] = there, found, set(b.uses.values()), wide
        self.sets[fn] = self.ones(a), self.ones(b)
        # functions it's handed to, where both hand it over in the same argument
        now = {k: (to, state) for k, to, state in b.at_call}
        for k, to, state in a.at_call:
            j = pairs.get(k)
            if to is None or j not in now or to in self.takes or self.old.index(to) is None or self.common(to):
                continue
            for arg in [*range(len(a.order)), "out"] if self.old.arm else range(len(a.order)):
                r = a.reg(arg)
                if a.whole(state.get(r), k) and b.whole(now[j][1].get(r), j) and self.became(to) == now[j][0]:
                    self.take(to, arg)

    def out(self):
        """The functions that hand one to those."""
        size = self.old.ends - self.old.starts
        todo = set()
        for fn in self.seeds:
            users = sorted((u for u in self.g.a.users(fn) if size[u] <= LARGEST), key=lambda u: size[u])
            todo.update(users[:USERS])
        for u in sorted(todo):
            fn = int(self.old.starts[u])
            if fn not in self.seen:
                self.follow(fn)

    @staticmethod
    def ones(t):
        """The offsets of the single bytes that a function sets to 1."""
        out = set()
        for k, raw in t.puts.items():
            if k in t.uses and len(raw) <= 2 and set(raw) == {1}:
                out |= {t.uses[k] + n for n in range(len(raw))}
        return tuple(sorted(out))

    def flags(self, offsets):
        """(the bytes that the new code sets to 1 where the old one set exactly these, why): flags have no order, so
        only the whole set can be told."""
        near = max(offsets) + 0x40  # (what lies behind the struct on the stack isn't in it)
        said = {tuple(o for o in now if o < near) for was, now in self.sets.values() if was == tuple(sorted(offsets))}
        if len(said) != 1 or len(now := said.pop()) != len(offsets):
            return None, "no function sets just these" if not said else "their number changed"
        used = {o for got in self.seen.values() if got for o in got[2]}
        return now, "as Phoenix's own code sets them" if used >= set(now) else ""

    def votes(self, offset):
        """{new offset: places that say so}"""
        out = defaultdict(set)
        for got in self.seen.values():
            for place, there in got[1].get(offset, ()) if got else ():
                out[there].add(place)
        return out

    def prove(self, offset):
        """(new offset, why) or (None, why not)."""
        there, why = self.told(offset)
        if there is None:
            return there, why
        # two fields don't move to the same place: one of them is a copy of raw bytes, not a field
        n = self.weight(offset, there)
        for other in {o for got in self.seen.values() if got for o in got[1]} - {offset}:
            if self.told(other)[0] == there and 2 * self.weight(other, there) > n:
                return None, f"{other:#x} would be {there:#x} too"
        return there, why

    def says(self, offset, there):
        """How many places name this new offset, also as a part of a wider write."""
        return len(self.votes(offset)[there] | self.covered(offset)[there])

    def weight(self, offset, there):
        return len(self.votes(offset)[there])

    def covered(self, offset):
        """Votes of wider writes that this byte is a part of."""
        out = defaultdict(set)
        for got in self.seen.values():
            for (was, size), places in got[3].items() if got else ():
                if was < offset < was + size:
                    for place, there in places:
                        out[there + offset - was].add(place)
        return out

    def told(self, offset):
        votes = self.votes(offset)
        if sum(map(len, votes.values())) == 1:  # a wider write may be the second proof
            for there, places in self.covered(offset).items():
                votes[there] |= places
        if not votes:  # the function that fills the whole struct is as it was
            for there, places in self.covered(offset).items():
                whole = {self.old.index(self.old.bounds(p)[0]) for p in places} & {
                    self.old.index(f) for f in self.seeds
                }
                if there == offset and any(
                    self.g.a.hash[i] == self.g.b.hash[self.g.function(i)] for i in whole if self.g.function(i)
                ):
                    return there, "what fills the struct is the same code"
        said = ", ".join(f"{x:#x} in {len(p)} places" for x, p in sorted(votes.items(), key=lambda v: -len(v[1])))
        if not votes:
            return None, "nothing that uses it could be lined up"
        there, places = max(votes.items(), key=lambda v: len(v[1]))
        if len(places) < AHEAD * (sum(map(len, votes.values())) - len(places)):
            return None, f"they don't agree: {said}"
        functions = len({self.old.bounds(p)[0] for p in places})
        return (there, said) if len(places) >= PROOFS + (functions == 1) else (None, f"only {said}")


def handed_on(matcher, offset, fns, width="dword"):
    """The new offset of a value that is read from a struct just to hand it, as the second argument, to one of these
    functions: {new offset: functions that say so}. The struct is told by what its value is for."""
    g, old, new = matcher.graph, matcher.old, matcher.new
    out = defaultdict(set)
    now = {matcher.function(f).addr for f in fns} - {None}
    for u in sorted({int(u) for f in fns for u in g.a.users(f)}):
        a = int(old.starts[u])
        if old.ends[u] - a > LARGEST or (j := g.function(u)) is None:
            continue
        x, y = Track(old, old.function(a)), Track(new, new.function(int(new.starts[j])))
        reads = [k for k, i in enumerate(x.fn.ins) if reads_second(x, k, width) == offset and called_next(x, k) in fns]
        if reads:
            pairs = lined_up(x, y)
            for k in reads:
                j = pairs.get(k)
                if j is not None and called_next(y, j) in now and (there := reads_second(y, j, width)) is not None:
                    out[there].add(a)
    return out


def reads_second(t, k, width="dword"):
    """The offset that instruction k reads the second argument from, if it does that."""
    i, r = t.fn.ins[k], t.reg(1)
    m = PLACE.search(i.ops)
    first = i.ops.split(",")[0]
    if i.name not in ("mov", "ldr") or not m or "[" in first or full(first) != r or full(m[1]) == t.sp:
        return None
    if (width == "dword") != (first != full(first)):
        return None
    return number(m[3]) if m[3] else 0


def called_next(t, k):
    """The function called soon after instruction k."""
    return next(
        (
            t.called(j)
            for j in range(k + 1, min(k + 5, len(t.fn.ins)))
            if t.fn.ins[j].name in ("call", "bl", "blr", "jmp", "b")
        ),
        None,
    )
