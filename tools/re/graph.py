# SPDX-License-Identifier: GPL-3.0-or-later
"""Finds functions and data whose code changed, by who uses them and what they use (see port.py).

match.py goes by a function's own bytes. A test version of Phoenix changes too many of those, but most of its callers
still are what they were. So: every function's code without its addresses is hashed, what is once in both programs is an
anchor, and the calls and loads of a caller are lined up with its new self's. Each caller that then names the same new
address is one vote.
"""

import difflib
import re
from collections import Counter

import numpy as np

USERS = 40  # of the functions that use something, ask so many
MEMORY = [0xFF, 0x8D, 0x8B, 0x89, 0x8A, 0x88, 0x3B, 0x39, 0x03, 0x2B, 0x23, 0x0B, 0x33, 0x63, 0x85]
NUMBER = [0x80, 0x81, 0x83, 0xC6, 0xC7, 0xF6, 0xF7]
RARE = 12  # what's used in more places than this tells little
SAME = 0.6  # code that counts as the same function's, changed
LONGEST = 3000  # places in a caller that refer to something: longer ones cost too much
DEEP = 2  # how far to go when a caller is no anchor either
VOTES = 2  # callers that have to agree, and nobody else may come near:
CLEAR = 4  # so many times the votes of the next one


def shape(i):
    """An instruction without its numbers."""
    return i.name + " " + re.sub(r"(?<![a-z0-9])-?(0x[0-9a-f]+|\d+)\b", "#", i.ops)


class Index:
    """Every place in a program's code that refers to something, and a hash of every function without them."""

    def __init__(self, img):
        self.img = img
        self.text = max((s for s in img.sections if s.code), key=lambda s: s.filesz)
        pos, target, free = (self._arm if img.arm else self._x86)()
        slots, values = (img.slots, img.values) if len(img.slots) else (np.array([-1]), np.array([-1]))
        got = np.searchsorted(slots, target)
        got[got == len(slots)] = 0
        held = slots[got] == target
        inside = np.zeros(len(target), bool)
        for s in img.sections:
            if s.name == ".got" or s.name.endswith(",__got"):
                inside |= (target >= s.va) & (target < s.va + s.size)
        self.via = held & inside
        self.target = straight = np.where(self.via, values[got], target)
        if not img.arm and (stubs := self._stubs()):
            a = np.array(sorted(stubs), np.int64)
            i = np.minimum(np.searchsorted(a, self.target), len(a) - 1)
            self.target = np.where(
                a[i] == self.target, np.array([stubs[x] for x in a.tolist()], np.int64)[i], self.target
            )
        self.pos = pos
        self.owner = self._owner(pos)
        keep = self.owner >= 0
        self.pos, self.target, self.owner = self.pos[keep], self.target[keep], self.owner[keep]
        order = np.argsort(straight[keep], kind="stable")
        self._straight = straight[keep][order], self.pos[order]
        self.by_target = np.argsort(self.target, kind="stable")
        self._targets = self.target[self.by_target]
        self.hash = self._hash(free)
        self._texts = None

    def _owner(self, pos):
        i = np.searchsorted(self.img.starts, pos, side="right") - 1
        return np.where((i >= 0) & (pos < self.img.ends[i]), i, -1)

    def _known(self, target):
        ok = np.zeros(len(target), bool)
        for s in self.img.sections:
            ok |= (target >= s.va) & (target < s.va + s.size)
        return ok

    def _in_code(self, target):
        return (target >= self.text.va) & (target < self.text.va + self.text.size)

    def _stubs(self):
        """{function that only jumps: where to} (x86-64: jmp, or jmp through a slot)."""
        img, s, out = self.img, self.text, {}
        size = img.ends - img.starts
        for n, first in ((5, (0xE9,)), (6, (0xFF, 0x25))):
            for a in img.starts[(size == n) & (img.starts >= s.va) & (img.starts < s.va + s.filesz)].tolist():
                raw = img.read(a, n)
                if raw[: len(first)] == bytes(first):
                    to = a + n + int.from_bytes(raw[-4:], "little", signed=True)
                    to = img.pointer(to) if n == 6 else to
                    if to is not None and img.index(to) is not None:
                        out[a] = to
        return out

    def _x86(self):
        s, out, free = self.text, [], []
        code = self.img.u8[s.off : s.off + s.filesz]
        step = 1 << 25
        for lo in range(0, len(code) - 8, step):
            c = code[lo : lo + step + 8]
            n = len(c) - 8
            rel = (c[:n] == 0xE8) | (c[:n] == 0xE9)
            memory = (c[1 : n + 1] & 0xC7) == 5
            # call and jmp, lea, mov, cmp, add; after 0f all the others that load or store; and the ones with a number
            # behind the address
            memory &= np.isin(c[:n], MEMORY) | np.isin(c[:n], NUMBER) | (np.concatenate(([0], c[: n - 1])) == 0x0F)
            k = np.concatenate((np.nonzero(rel)[0] + 1, np.nonzero(memory)[0] + 2)).astype(np.int64)
            v = sum(c[k + i].astype(np.uint32) << (8 * i) for i in range(4)).view(np.int32).astype(np.int64)
            # a number behind the address is part of the distance
            jump = np.arange(len(k)) < rel.sum()
            op = np.where(jump, c[k - 1], c[k - 2])
            size = np.select([np.isin(op, [0x80, 0x83, 0xC6]), np.isin(op, [0x81, 0xC7])], [1, 4], 0)
            size = np.where((op & 0xFE == 0xF6) & (c[k - 1] == 5), np.where(op == 0xF6, 1, 4), size)
            size = np.where((size == 4) & ((c[k - 3] == 0x66) | (c[k - 4] == 0x66)), 2, size)
            size = np.where(~jump & (c[k - 3] == 0x0F), 0, size)
            t = s.va + lo + k + 4 + v + size
            # chance bytes look like addresses too: a call goes to a function's start or another code section, one
            # through memory reads a slot, and only lea takes the address of code
            here = self._in_code(t)
            i = np.minimum(np.searchsorted(self.img.starts, t), len(self.img.starts) - 1)
            known = self._known(t)
            ok = known & np.where(
                jump,
                ~here | (self.img.starts[i] == t),
                np.where(op == 0xFF, ~here & (t % 8 == 0), ~here | (op == 0x8D)),
            )
            free.append((s.va + lo + k[ok], 4, 0))
            out.append((s.va + lo + k[ok], t[ok]))
        pos, target = (np.concatenate(x) for x in zip(*out, strict=True))
        order = np.argsort(pos, kind="stable")
        return pos[order], target[order], free

    def _arm(self):
        s = self.text
        w = np.frombuffer(self.img.m, dtype="<u4", count=s.filesz // 4, offset=s.off)
        i = np.nonzero((w & 0x7C000000) == 0x14000000)[0]
        imm = (w[i] & 0x3FFFFFF).astype(np.int64)
        to = s.va + 4 * i + 4 * np.where(imm >> 25, imm - (1 << 26), imm)
        far = self._owner(to) != self._owner(s.va + 4 * i)
        pos, target, free = [s.va + 4 * i[far]], [to[far]], [(s.va + 4 * i[far], 4, 0)]
        i = np.nonzero((w & 0x9F000000) == 0x90000000)[0]
        v = w[i].astype(np.int64)
        imm = (v >> 5 & 0x7FFFF) << 2 | v >> 29 & 3
        page = (s.va + 4 * i & ~0xFFF) + (np.where(imm >> 20, imm - (1 << 21), imm) << 12)
        free.append((s.va + 4 * i, 4, 0))
        left = np.ones(len(i), bool)
        for near in range(1, 9):
            j = np.minimum(i + near, len(w) - 1)
            x = w[j]
            uses = left & ((x >> 5 & 31) == (w[i] & 31))
            add = uses & ((x & 0x7FC00000) == 0x11000000)
            load = uses & ((x & 0x3B000000) == 0x39000000)
            scale = np.where(add, 0, np.where((x >> 26 & 1) & (x >> 23 & 1) & (x >> 30 == 0), 4, x >> 30))
            hit = add | load
            pos.append(s.va + 4 * j[hit])
            target.append(page[hit] + ((x[hit] >> 10 & 0xFFF).astype(np.int64) << scale[hit]))
            free.append((s.va + 4 * j[hit], 4, 0))
            left &= ~hit
        pos, target = np.concatenate(pos), np.concatenate(target)
        ok = self._known(target)
        pos, target = pos[ok], target[ok]
        order = np.argsort(pos, kind="stable")
        return pos[order], target[order], free

    def _hash(self, free):
        """One number for each function: its bytes, with addresses taken as 0."""
        s, img = self.text, self.img
        code = np.array(img.u8[s.off : s.off + s.filesz])
        for pos, size, _ in free:
            for k in range(size):
                at = pos - s.va + k
                code[at[at < len(code)]] = 0
        rng = np.random.default_rng(1)
        weights = rng.integers(1, 1 << 63, 1 << 16, dtype=np.uint64) | np.uint64(1)
        out = np.zeros(len(img.starts), np.uint64)
        inside = np.nonzero((img.starts >= s.va) & (img.ends <= s.va + s.filesz))[0]
        sizes = img.ends[inside] - img.starts[inside]
        cuts = np.searchsorted(np.cumsum(sizes), np.arange(0, sizes.sum() + (1 << 24), 1 << 24))
        for a, b in zip(cuts, cuts[1:], strict=False):
            if a == b:
                continue
            n = sizes[a:b]
            first = np.concatenate(([0], np.cumsum(n)[:-1]))
            nth = np.arange(n.sum()) - np.repeat(first, n)
            at = nth + np.repeat(img.starts[inside[a:b]] - s.va, n)
            each = (code[at].astype(np.uint64) + np.uint64(1)) * (
                weights[nth & 0xFFFF] + (nth >> 16).astype(np.uint64) * np.uint64(0x9E3779B97F4A7C15)
            )
            out[inside[a:b]] = np.add.reduceat(each, first)
        return out

    def users(self, addr, most=None):
        """The numbers of the functions that use addr, or None if it's in more than `most` places."""
        a, b = np.searchsorted(self._targets, [addr, addr + 1])
        if most and b - a > most:
            return None
        return sorted(set(self.owner[self.by_target[a : min(b, a + 4000)]].tolist()))

    def texts(self):
        """{hash of the 32 bytes there: address} of the data that code refers to, each once in the program."""
        if self._texts is None:
            t, img = np.unique(self._targets), self.img
            at = np.full(len(t), -1, np.int64)
            for s in img.sections:
                if not s.code and s.filesz:
                    k = (t >= s.va) & (t + 32 <= s.va + s.filesz)
                    at[k] = t[k] - s.va + s.off
            t, at = t[at >= 0], at[at >= 0]
            raw = img.u8[at[:, None] + np.arange(32)]
            ok = ((raw[:, :12] >= 0x20) & (raw[:, :12] < 0x7F)).all(axis=1)
            t, raw = t[ok], raw[ok].astype(np.uint64)
            weights = np.random.default_rng(2).integers(1, 1 << 63, 32, dtype=np.uint64)
            h, first, count = np.unique((raw * weights).sum(axis=1), return_index=True, return_counts=True)
            self._texts = {x: int(t[i]) for x, i, n in zip(h.tolist(), first, count, strict=True) if n == 1}
            self.text_at = {a: x for x, a in self._texts.items()}
        return self._texts

    def sites(self, addr):
        """The places that refer to addr, straight or through a slot. (A function that only jumps there is one of them.)"""
        a, b = np.searchsorted(self._straight[0], [addr, addr + 1])
        return sorted(self._straight[1][a:b].tolist())

    def refs(self, fn):
        """[(offset, target)] of function number fn, in order."""
        start = int(self.img.starts[fn])
        a, b = np.searchsorted(self.pos, [start, int(self.img.ends[fn])])
        return [(p - start, t) for p, t in zip(self.pos[a:b].tolist(), self.target[a:b].tolist(), strict=True)]


class Graph:
    def __init__(self, old, new):
        self.old, self.new = old, new
        self.a, self.b = Index(old), Index(new)
        self.anchor = self._anchors()  # number of an old function -> its new one's, or -1
        self._now = {}
        self._pairs = {}
        self._tokens = {}
        self.hide = None  # for measuring: this old function counts as unknown

    def _anchors(self):
        ha, hb = self.a.hash, self.b.hash
        ua, ia, ca = np.unique(ha, return_index=True, return_counts=True)
        ub, ib, cb = np.unique(hb, return_index=True, return_counts=True)
        both, x, y = np.intersect1d(ua, ub, assume_unique=True, return_indices=True)
        big = (self.old.ends - self.old.starts)[ia[x]] >= 32
        ok = (ca[x] == 1) & (cb[y] == 1) & (both != 0) & big
        out = np.full(len(ha), -1, np.int64)
        out[ia[x][ok]] = ib[y][ok]
        self.unique = out >= 0
        # copies of the same code: the ones right beside an anchor, in the same order
        for _ in range(6):
            for way in (1, -1):
                i = np.nonzero(out >= 0)[0]
                i = i[(i + way >= 0) & (i + way < len(ha))]
                j = out[i] + way
                keep = (j >= 0) & (j < len(hb))
                i, j = i[keep] + way, j[keep]
                keep = (out[i] < 0) & (ha[i] == hb[j]) & (ha[i] != 0)
                out[i[keep]] = j[keep]
        # two old ones can't be the same new one
        used, count = np.unique(out[out >= 0], return_counts=True)
        out[np.isin(out, used[count > 1])] = -1
        for _ in range(3):
            self._drop(out)
        self.unique &= out >= 0
        return out

    def _drop(self, anchor):
        """Short code can be the same by chance. Such an anchor calls something else than it did: unless more of what
        it uses agrees with the other anchors than not, it goes."""
        i = np.nonzero(anchor >= 0)[0]
        j = anchor[i]
        ends = [
            np.searchsorted(x.pos, y)
            for x, y in (
                (self.a, self.old.starts[i]),
                (self.a, self.old.ends[i]),
                (self.b, self.new.starts[j]),
                (self.b, self.new.ends[j]),
            )
        ]
        same = (ends[1] - ends[0] == ends[3] - ends[2]) & (ends[1] > ends[0])
        i, count = i[same], (ends[1] - ends[0])[same]
        nth = np.arange(count.sum()) - np.repeat(np.concatenate(([0], np.cumsum(count)[:-1])), count)
        was = self.a.target[np.repeat(ends[0][same], count) + nth]
        now = self.b.target[np.repeat(ends[2][same], count) + nth]
        x, y = (np.searchsorted(img.starts, t) for img, t in ((self.old, was), (self.new, now)))
        x[x == len(self.old.starts)] = 0
        y[y == len(self.new.starts)] = 0
        good = self.old.starts[x] == was
        there = np.where(good, anchor[x], -1)
        agree = (there >= 0) & (self.new.starts[y] == now) & (there == y)
        other = (there >= 0) & ~agree
        owner = np.repeat(i, count)
        plus = np.bincount(owner[agree], minlength=len(anchor))
        minus = np.bincount(owner[other], minlength=len(anchor))
        anchor[(minus > 0) & (minus >= plus)] = -1

    def token(self, side, addr):
        """What a reference leads to, in a form that can be compared between the builds."""
        key = (side, addr)
        if key not in self._tokens or self.hide is not None:
            img = self.old if side == 0 else self.new
            i = img.index(addr)
            if i is not None:
                if side == 0:
                    there = int(self.anchor[i]) if i != self.hide else -1
                    t = ("f", there) if there >= 0 else ("?", None)
                else:
                    t = ("f", i)
            else:
                raw = img.read(addr, 24)
                s = img.section_of(addr)
                holds = any(img.pointer(addr + k - addr % 8) is not None for k in (0, 8, 16))
                t = ("d", raw) if raw.strip(b"\0") and not holds else ("p", s and s.name)
            if self.hide is not None:
                return t
            self._tokens[key] = t
        return self._tokens[key]

    def lined_up(self, i, j):
        """The references of old function i beside those of new function j: [(old target, new target)] where what
        comes before and after is the same."""
        key = (i, j)
        if key in self._pairs and self.hide is None:
            return self._pairs[key]
        x, y = self.a.refs(i), self.b.refs(j)
        out = []
        if len(x) <= LONGEST and len(y) <= LONGEST:
            if len(x) == len(y) and self.a.hash[i] == self.b.hash[j]:
                out = [(p[1], q[1]) for p, q in zip(x, y, strict=True)]
            else:
                tx, ty = [self.token(0, t) for _, t in x], [self.token(1, t) for _, t in y]
                known = {t[1] for t in tx if t[0] == "f"}
                ty = [("?", None) if t[0] == "f" and t[1] not in known else t for t in ty]
                blocks = difflib.SequenceMatcher(None, tx, ty, autojunk=len(tx) * len(ty) > 4_000_000)
                for a, b, n in blocks.get_matching_blocks():
                    sure = [tx[a + k][0] in "fd" for k in range(n)]
                    for k in range(n):
                        if tx[a + k][0] == "f":
                            continue
                        # a known one close by on both sides, or at the function's end there
                        before = any(sure[max(0, k - 3) : k]) or (a + k < 3 and b + k == a + k)
                        after = any(sure[k + 1 : k + 4])
                        after |= a + k >= len(tx) - 3 and len(tx) - a == len(ty) - b
                        near = abs(x[a + k][0] - x[a][0] - y[b + k][0] + y[b][0]) < 64
                        if before and after and near:
                            out.append((x[a + k][1], y[b + k][1]))
        if self.hide is None:
            self._pairs[key] = out
        return out

    def votes(self, addr, depth=DEEP, skip=()):
        """{new address: votes} for old address addr, one from each function that uses it."""
        users = [u for u in self.a.users(addr) if u not in skip]
        size = self.old.ends - self.old.starts
        users.sort(key=lambda u: (self.anchor[u] < 0, size[u]))
        out, asked = Counter(), 0
        for u in users:
            if self.old.starts[u] == addr:
                continue
            j = int(self.anchor[u])
            if j < 0:
                if depth <= 0 or sum(out.values()) >= 8:
                    continue
                at = self.function(u, depth - 1, (*skip, u))
                if at is None:
                    continue
                j = at
            named = Counter(q for p, q in self.lined_up(u, j) if p == addr)
            if named:
                out[named.most_common(1)[0][0]] += 1
            asked += 1
            if asked >= USERS:
                break
        return out

    def by_uses(self, i):
        """{new function number: score}: which functions use the same rare things as old function i. One
        that only it used counts 1, one that more use less."""
        out = Counter()
        seen = set()
        for _, t in self.a.refs(i):
            if t in seen or len(seen) > 80:
                continue
            seen.add(t)
            was = self.a.users(t, RARE)
            if was is None:
                continue
            kind, there = self.token(0, t)
            if kind == "f":
                there = int(self.new.starts[there])
            elif kind == "d":
                found = self.twin(t)
                if found is None:
                    continue
                there = found
            else:
                continue
            now = self.b.users(there, RARE) or ()
            for u in now:
                out[u] += 2 / (len(was) + len(now))
        return out

    def twin(self, addr):
        """A text that's once in both programs."""
        there = self.b.texts()
        self.a.texts()
        return there.get(self.a.text_at.get(addr))

    def beside(self, i):
        """The new function between the same two anchors as old function i."""
        if not 0 < i < len(self.anchor) - 1:
            return None
        a, b = int(self.anchor[i - 1]), int(self.anchor[i + 1])
        return a + 1 if a >= 0 and b == a + 2 else None

    @staticmethod
    def clear(votes, least, ahead=CLEAR):
        """What most votes name, if nothing speaks against it."""
        top = votes.most_common(2)
        if not top or top[0][1] < least or (len(top) > 1 and top[0][1] < ahead * top[1][1]):
            return None
        return top[0][0]

    def function(self, i, depth=DEEP, skip=()):
        """The number of the new function that old function i became, or None."""
        if self.anchor[i] >= 0 and i != self.hide:
            return int(self.anchor[i])
        key = (i, depth)
        if key not in self._now or self.hide is not None:
            self._now[key] = None
            got, _why = self.find(int(self.old.starts[i]), depth, skip)
            found = None if got is None else self.new.index(got)
            if self.hide is not None:
                return found
            self._now[key] = found
        return self._now[key]

    def holder(self, i):
        """The new function that has old function i's code in it: itself, or the one it was built into."""
        j = self.function(i)
        if j is None:
            j = self.clear(self.by_uses(i), CLEAR)
        return j

    def like(self, i, j):
        """How much of the two functions' code is the same, 0 to 1. Told by what they refer to, and their size."""
        if self.a.hash[i] == self.b.hash[j]:
            return 1.0
        x, y = self.old.ends[i] - self.old.starts[i], self.new.ends[j] - self.new.starts[j]
        if min(x, y) < 48 or min(x, y) < 0.7 * max(x, y):
            return 0.0
        img = [self.old.function(int(self.old.starts[i])), self.new.function(int(self.new.starts[j]))]
        a, b = ([shape(k) for k in f.ins] for f in img)
        return difflib.SequenceMatcher(None, a, b, autojunk=len(a) * len(b) > 4_000_000).ratio()

    def find(self, addr, depth=DEEP, skip=()):
        """(new address, why) of an old address, or (None, why not). Two kinds of evidence have to name it, or many
        callers, and no kind may name another."""
        i = self.old.index(addr)
        votes = self.votes(addr, depth, skip)
        named = self.clear(votes, 1)
        count = votes[named] if named is not None else 0
        if i is None:
            if count >= VOTES:
                return named, f"{count} functions that used it use this now"
            return None, "too few of the functions that use it could be lined up" if not votes else "they don't agree"
        if named is not None and self.new.index(named) is None:
            return None, "what its callers use now is no function's start"
        if votes and named is None:
            return None, "its callers don't agree"
        uses = self.by_uses(i)
        says = {}  # new function number -> why
        if count:
            says[self.new.index(named)] = [f"called by {count} function{'s' * (count > 1)} that called it"]
        user = self.clear(uses, 0.6, 2)
        if user is not None:
            says.setdefault(user, []).append(f"uses the same rare things ({uses[user]:.1f})")
        elif says and uses and uses[next(iter(says))] == max(uses.values()) >= 0.5:
            says[next(iter(says))].append("one of the few that use the same rare thing")
        side = self.beside(i)
        if side is not None:
            says.setdefault(side, []).append("between the same two functions")
        if not says:
            return None, "nothing that uses it could be lined up"
        best = max(says, key=lambda j: (len(says[j]), j == (named is not None and self.new.index(named))))
        if len(says) > 1 and not (count >= 4 * VOTES and int(self.new.starts[best]) == named):
            return None, "what calls it, what it uses and its place name different functions"
        why, like = says[best], self.like(i, best)
        if like >= SAME:
            why.append(f"{like:.0%} the same code")
        if len(why) > 1 or count >= VOTES:
            return int(self.new.starts[best]), ", ".join(why)
        return None, f"only {why[0]}, and its code is another"
