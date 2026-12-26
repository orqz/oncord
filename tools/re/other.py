# SPDX-License-Identifier: GPL-3.0-or-later
"""Fit oncord to a Phoenix build whose structs differ from the known ones, such as Discord Canary's.

    python -I tools/re/other.py KNOWN NEW            # the entry for preload/core/builds_canary.h
    python -I tools/re/other.py KNOWN NEW --out FILE

KNOWN is the Phoenix program of a build in oncord's own table, NEW the other one, both for the same OS.
port.py's matching finds the functions. This adds what a build with other structs needs:

    offsets into structs    structs.py follows each struct through both codes; two places have to agree
    the sidebar's frame     the calls that use a stack slot name it in both codes
    hooked functions        their first instructions, and whether they take the same arguments

What isn't proven isn't guessed: its line stays out and it's listed at the end. An entry with something missing from
its layout isn't written at all, since oncord would write to the wrong place. Needs capstone and numpy.
"""

import argparse
import re
import sys
import time
from collections import Counter
from functools import cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import numpy as np
from binary import Binary, fnv1a
from graph import SAME
from match import NOT_FOUND, Matcher
from port import known_version, version_of
from structs import AHEAD, PROOFS, Struct, handed_on, kept, lined_up
from tables import OTHER_FILE, PAGE_FILE, ROW, Porter, blank, closing, other_part, to_bytes
from track import Track, arguments, number, on_stack

# Where each struct is handed over: (function, argument), counted with the pointer to the result, "out", as the first
STYLE = [("DIVIDER", 0), ("TITLE_TEXT", 1), ("DESC_TEXT", 1)]
BUTTON = [("BUTTON_NEW", "out"), ("BUTTON_CLICK", "out"), ("BUTTON_CLICK", 1), ("BUTTON_RENDER", 0)]
IMAGE = [("NODE_IMAGE", "out")]
SETTINGS = [("INPUT_NEW", "out"), ("INPUT_RENDER", 1)]
BUILT = [("INPUT_RENDER", "out")]
NODE = [("INPUT_NODE", 0)]
INPUT = SETTINGS + BUILT + NODE  # the same up to INPUT_KIND
STRUCTS = ("style_", "button_", "image_", "input_")
OUT = {f for f, a in BUTTON + IMAGE + SETTINGS + BUILT if a == "out"}  # they return a struct

FIELDS = {
    "style_divider": (STYLE, 0x1000),
    "style_title": (STYLE, 0x1000),
    "button_icon": (BUTTON, 0x260),
    "button_only_icon": (BUTTON, 0x260),
    "button_size": (BUTTON, 0x260),
    "button_variant": (BUTTON, 0x260),
    "image_moves": (IMAGE, 0xA0),
    "input_placeholder": (INPUT, 0x478),
    "input_flags": (INPUT, 0x478),
    "input_mode": (INPUT, 0x478),
    "input_mode2": (INPUT, 0x478),
    "input_kind": (SETTINGS, 0x478),
    "input_rendered": (BUILT, 0x470),
    "input_id": (BUILT, 0x470),
    "input_node_id": (NODE, 0x478),
    "input_node_style": (NODE, 0x478),
}
# what only plugins use: only_plugins in core/found.c
FOR_PLUGINS = "CURRENT_VIEW DIV_NEW DIV_INTO_ANY DIV_FLEX DIV_FLEX_COL CHILDREN_PUSH ICON_RENDER".split()
KEPT = 0.2  # so much of an old function has to be in the new one
# a colour in the style, and the functions it is read for
COLOUR_OF = {"style_divider": ("BG", "BORDER_COLOR"), "style_title": ("TEXT_COLOR",)}
# functions that oncord can also call or hook in another form: (its field in struct layout, {old argument: new one})
FORMS = {
    "SIDEBAR_RENDER": ("sidebar_has_more", {0: 0, 1: 1, 2: 3, 3: 4}),
    "SWITCH_ROW": ("switch_row_text", {0: 0, 1: 1, 3: 5, 4: 6, 6: 7}),
}


class Other:
    def __init__(self, root, matcher, known, version, also=None):
        self.root, self.m, self.old, self.new = Path(root), matcher, matcher.old, matcher.new
        self.version = version
        self.porter = Porter(root, matcher, known, version)
        self.unproven = {}  # name -> why
        self.layout, self.starts, self.frame = {}, {}, {}
        self.forms, self.borrowed = [], []
        self.structs, self.also = {}, also or {}

    def solve(self):
        p = self.porter
        p.collect()
        self.table = next(x for t in p.tables if t.name == "oncord" for x in t.parts if "[TRANSLATE]" in self.text(x))
        p.solve_part(self.table)
        self.items = {i.name: i for i in self.table.items}
        self.was = {n: i.old for n, i in self.items.items()}
        self.now = {n: i.place.addr for n, i in self.items.items() if i.place.kind != NOT_FOUND}
        for name, item in self.items.items():
            if name in self.now or name.endswith("_START"):
                continue
            got, why = self.look(self.was[name])
            got = got or self.copy(self.was[name])
            if got is None:
                self.unproven[name] = why or item.place.why
            else:
                self.now[name] = got
                self.m.by_hand(self.was[name], got)
        for name, there in list(self.now.items()):
            if (got := self.sure(self.was[name], there)) is None:
                self.unproven[name] = "one of the copies of its code, but not which"
                del self.now[name]
            else:
                self.now[name] = got
        self.fields()
        self.sidebar()
        self.hooks()
        self.takes()
        return self

    def text(self, part):
        return self.porter.text[part.path][part.start : part.end]

    # functions that port.py's matching leaves out

    def look(self, addr, deep=2):
        """(the new address, why) of an old function, from the code or the table that leads to it."""
        i = self.old.index(addr)
        if i is None:
            return None, ""
        got = self.m.function(addr) if deep < 2 else None
        if got and got.addr is not None:
            return got.addr, got.why
        got = self.by_callers(addr, deep) if len(self.m.graph.a.users(addr)) else self.by_table(i, addr, deep)
        return got if got[0] is not None else (self.by_calls(addr) or got)

    def copy(self, addr, deep=1):
        """One of its copies, if they do the same. Where some differ deeper in, the old code has to say which."""
        g, i = self.m.graph, self.old.index(addr)
        found = [] if i is None else [int(self.new.starts[j]) for j in np.flatnonzero(g.b.hash == g.a.hash[i])]
        if not 1 < len(found) <= 200:
            return None
        kinds = []
        for a in found:
            if not any(alike(self.new, k, self.new, a) for k in kinds):
                kinds.append(a)
        used = [[self.new.resolve(r.target) for r in self.new.function(k).refs] for k in kinds]
        apart = [
            n for n, t in enumerate(zip(*used, strict=True)) if not all(alike(self.new, t[0], self.new, x) for x in t)
        ]
        old = [self.old.resolve(r.target) for r in self.old.function(addr).refs]
        if any(n >= len(old) for n in apart):
            return None
        if not apart:
            return kinds[0]
        left, says = range(len(kinds)), 0
        for n in apart:  # what they call where they differ: is that what the old one's became?
            became = None if self.old.index(old[n]) is None else self.m.function(old[n]).addr
            if became is not None:
                left = [k for k in left if used[k][n] == became]
                says += 2 if deep and self.sure(old[n], became, deep - 1) == became else 1
        if says >= 2 and len(left) < 2:
            return kinds[left[0]] if left else None
        if says and len(left) < len(kinds):  # more than one, or it has copies itself: the callers have to say it too
            said = [a for a, fns in self.led_to(addr, deep).items() if len(fns) >= PROOFS]
            fits = [k for k in left if any(alike(self.new, kinds[k], self.new, a) for a in said)]
            return kinds[fits[0]] if len(fits) == len(said) == 1 else None
        for n in apart:
            if self.old.index(old[n]) is not None:
                fits = self.nearest(old[n], [to[n] for to in used])
            elif leaf := self.leaf(self.old, old[n]):
                fits = self.only(leaf, [self.leaf(self.new, to[n]) for to in used])
            else:
                continue
            return None if fits is None else kinds[fits]
        return None

    @staticmethod
    def leaf(img, addr):
        """The function that it is, or that a closure's vtable calls."""
        for a in (addr, *(img.pointer(addr + n) for n in (32, 24))) if img.index(addr) is None else (addr,):
            if a is not None and img.index(a) is not None and len(img.function(a).ins) > 1:
                return a
        return None

    def only(self, was, now):
        """Which one is the old function: the number of the one that has nothing different that only it has different."""
        x = [(i.name, i.ops) for i in self.old.function(was).ins]
        apart = {}
        for n, a in enumerate(now):
            y = [] if a is None else [(i.name, i.ops) for i in self.new.function(a).ins]
            if len(x) == len(y):
                apart[n] = {(k, new) for k, (old, new) in enumerate(zip(x, y, strict=True)) if old != new}
        if apart:
            often = Counter(d for found in apart.values() for d in found)
            same = [n for n, found in apart.items() if all(often[d] > 1 for d in found)]
            return same[0] if len(same) == 1 else None
        return self.nearest(was, now)

    def nearest(self, was, now):
        """The number of the one that has most of an old function's code."""
        like = [0 if self.new.index(a or 0) is None else self.kept(was, a) for a in now]
        best = sorted(((x, n) for n, x in enumerate(like)), reverse=True)
        return best[0][1] if best[0][0] >= KEPT and best[0][0] >= 4 * best[1][0] else None

    def copied(self, there):
        """Is there other code like it? Then a caller's code, lined up, may name the wrong one: a menu's entries, say."""
        g, j = self.m.graph, self.new.index(there)
        return np.count_nonzero(g.b.hash == g.b.hash[j]) > 1

    def led_to(self, addr, deep=0):
        """{what the code that used addr uses at the same place now: the old functions that say so}"""
        g, said = self.m.graph, {}
        for u in g.a.users(addr)[:80]:
            fn = int(self.old.starts[u])
            if self.old.ends[u] - fn > 0xC000:
                continue
            j = g.holder(u)
            there = int(self.new.starts[j]) if j is not None else self.look(fn, deep - 1)[0] if deep else None
            if there is None:
                continue
            a, b = Track(self.old, self.old.function(fn)), Track(self.new, self.new.function(there))
            pairs = lined_up(a, b)
            for k, t in a.refs.items():
                if self.old.resolve(t) == addr and pairs.get(k) in b.refs:
                    said.setdefault(self.new.resolve(b.refs[pairs[k]]), set()).add(fn)
        return said

    def by_callers(self, addr, deep):
        """Its callers, lined up instruction by instruction."""
        said = sorted(self.led_to(addr, deep).items(), key=lambda s: -len(s[1]))
        if not said:
            return None, ""
        there, fns = said[0]
        if len(said) > 1 and not (len(fns) >= 3 * len(said[1][1]) and any(self.unchanged(f, deep) for f in fns)):
            return None, "its callers use different functions now"
        i, j = self.old.index(addr), self.new.index(there)
        if j is None:
            return None, "what its callers use now is no function's start"
        if len(fns) < 4 and self.copied(there) and not any(self.unchanged(f, deep) for f in fns):
            return None, "there are copies of it, and the code that calls it changed"
        like = self.m.graph.like(i, j)
        if len(fns) < 2 and like < SAME:
            kept = self.kept(addr, there)
            if kept < KEPT:
                return None, "only one caller names it, and its code is another"
            return there, f"used at the same place by 1 function, {kept:.0%} of its code is still in one piece"
        return there, f"used at the same place by {len(fns)} functions, {like:.0%} the same code"

    def sure(self, addr, there, deep=1):
        """The same place, or the right one of its copies, or None: a menu's entries, say, are copies of each other that
        differ in one number deeper in, and a caller that changed may well name the wrong one."""
        i, j = self.old.index(addr), self.new.index(there)
        if i is None or j is None or not self.copied(there) or self.m.graph.a.hash[i] != self.m.graph.b.hash[j]:
            return there
        if (one := self.copy(addr, deep)) is not None:
            return there if alike(self.new, one, self.new, there) else one
        said = self.led_to(addr, 1).get(there, ())
        return (
            there
            if len(said) > 3 or any(self.unchanged(f, deep) or self.one_of(f, addr, there) for f in said)
            else None
        )

    def one_of(self, fn, addr, there):
        """Does this caller call just one of those copies, then and now? So no other can be meant."""
        g, now = self.m.graph, self.look(fn, 0)[0]
        for img, graph, f, to in ((self.old, g.a, fn, addr), (self.new, g.b, now, there)):
            if f is None:
                return False
            used = {img.index(img.resolve(r.target)) for r in img.function(f).refs} - {None}
            if sum(graph.hash[i] == graph.hash[img.index(to)] for i in used) != 1:
                return False
        return True

    def unchanged(self, fn, deep):
        g, i = self.m.graph, self.old.index(fn)
        j = g.holder(i)
        there = int(self.new.starts[j]) if j is not None else self.look(fn, deep - 1)[0] if deep else None
        if there is None or not alike(self.old, fn, self.new, there):
            return False
        return not self.copied(there) or (deep > 0 and self.sure(fn, there, deep - 1) == there)

    def by_calls(self, addr):
        """A function that calls the same few functions that hardly any other calls, and still has much of its code."""
        if self.old.bounds(addr)[1] - addr > 0xC000:
            return None
        g, calls = self.m.graph, Counter()
        for t in {self.old.resolve(r.target) for r in self.old.function(addr).refs}:
            j = None if self.old.index(t) is None or len(g.a.users(t)) > 40 else g.function(self.old.index(t))
            users = [] if j is None else g.b.users(int(self.new.starts[j]))
            calls.update({int(self.new.starts[u]) for u in users if len(users) <= 40})
        near = [a for a, _ in calls.most_common(8) if self.new.bounds(a)[1] - a <= 0xC000]
        best = sorted(((self.kept(addr, a), a) for a in near), reverse=True)
        if not best or best[0][0] < KEPT or (len(best) > 1 and best[0][0] < 4 * best[1][0]):
            return None
        return best[0][1], f"it calls the same functions, and {best[0][0]:.0%} of its code is still in one piece"

    def kept(self, was, now):
        """How much of an old function is in the new one in runs of 8 or more instructions: the compiler may have put
        others into it. In two functions that have nothing to do with each other it's about 0.01."""
        a, b = Track(self.old, self.old.function(was)), Track(self.new, self.new.function(now))
        return kept(a, b) if len(a.fn.ins) >= 60 else 0

    def inside(self, addr, size):
        """The new place of instructions inside a function: (address, size, why) or None."""
        b = self.old.bounds(addr)
        there = b and self.look(b[0])[0]
        if there is None:
            return None
        a, c = Track(self.old, self.old.function(b[0])), Track(self.new, self.new.function(there))
        pairs = lined_up(a, c)
        first, end = a.fn.at.get(addr - b[0]), a.fn.at.get(addr - b[0] + size)
        many = None if first is None else (end or len(a.fn.ins)) - first
        now = [pairs.get(first + n) for n in range(many or 0)]
        if not now or None in now or now != list(range(now[0], now[0] + many)):
            return None
        last = c.fn.ins[now[-1]]
        start = there + c.fn.ins[now[0]].off
        return start, there + last.off + last.size - start, "the same instructions, lined up"

    def data(self, addr, size):
        """The new place of a constant whose bytes changed: what the code that used it uses now."""
        said = self.led_to(addr, 1)
        if not said:
            return None
        there, fns = max(said.items(), key=lambda s: len(s[1]))
        if len(fns) < PROOFS or len(fns) < AHEAD * (sum(map(len, said.values())) - len(fns)):
            return None
        return there, size, f"used at the same place by {len(fns)} functions"

    def by_table(self, i, addr, deep=0):
        """Its place in a table of pointers that is found itself."""
        said = set()
        for slot in self.old.slots_of(addr):
            for back in range(9):
                if not len(self.m.graph.a.users(slot - 8 * back)):
                    continue
                table = self.porter.place(slot - 8 * back).addr
                if table is None:
                    to = self.led_to(slot - 8 * back, max(0, deep - 1))
                    table = next(iter(to)) if len(to) == 1 else None
                there = self.new.pointer(table + 8 * back) if table is not None else None
                j = self.new.index(there) if there is not None else None
                if j is not None and self.m.graph.like(i, j) >= SAME:
                    said.add(there)
                break
        return (said.pop(), "its place in a table, and its code") if len(said) == 1 else (None, "")

    # offsets into structs

    def usual(self):
        text = blank((self.root / "preload/core/layout.h").read_text(encoding="utf-8"))
        text = text[text.index(" USUAL = {") :]
        out = {}
        for name, many, one in re.findall(r"\.(\w+) = (?:\{([^}]*)\}|(\w+))", text):
            out[name] = [int(x, 16) for x in many.split(",")] if many else int(one, 16)
        return out

    def struct(self, seeds, size):
        key = tuple(seeds), size
        if key not in self.structs:
            at = [(self.was[f], self.argument(f, a)) for f, a in seeds if f in self.now]
            self.structs[key] = Struct(self.m, at, size)
        return self.structs[key]

    def argument(self, fn, arg):
        """ARM hands the result's place over in a register of its own, so the others don't move up."""
        return arg - 1 if self.old.arm and arg != "out" and fn in OUT else arg

    def fields(self):
        for name, old in self.usual().items():
            if name not in FIELDS:
                continue
            s = self.struct(*FIELDS[name])
            got, why = s.flags(old) if isinstance(old, list) else s.prove(old)
            if got is None and name in COLOUR_OF:
                fns = [self.was[f] for f in COLOUR_OF[name] if f in self.now]
                votes = Counter({x: len(v) for x, v in handed_on(self.m, old, fns).items()})
                why = ", ".join(f"{x:#x} in {n} functions" for x, n in votes.most_common(4)) or why
                if votes and votes.most_common(1)[0][1] >= max(PROOFS, AHEAD * (votes.total() - max(votes.values()))):
                    got = votes.most_common(1)[0][0]
            if got is None:
                self.unproven[name] = why
            else:
                self.layout[name] = got

        self.as_elsewhere()

    def as_elsewhere(self):
        """The rest as another system's entry of the same build has it: the structs are the same on all of them. Only if
        what is proven here says the same."""
        for some in STRUCTS:
            names = [n for n in FIELDS if n.startswith(some) and n in self.also]
            if any(self.layout.get(n, self.also[n]) != self.also[n] for n in names):
                continue
            agree = sum(n in self.layout for n in names)
            for n in [n for n in names if n not in self.layout]:
                old, now = self.usual()[n], self.also[n]
                here = isinstance(now, int) and self.struct(*FIELDS[n]).says(old, now)
                if agree >= 4 or here:
                    self.layout[n] = now
                    del self.unproven[n]
                    self.borrowed.append(n)

    # the sidebar's frame

    def sidebar(self):
        got = self._sidebar()
        if isinstance(got, str):
            self.unproven["the sidebar's frame"] = got
        else:
            self.frame = got

    def _sidebar(self):
        need = ("SIDEBAR_RENDER", "SIDEBAR_ROW", "VEC_GROW")
        if any(n not in self.now for n in need):
            return "needs " + ", ".join(n for n in need if n not in self.now)
        page, entries, state = self.old_frame()
        fn, there = self.was["SIDEBAR_RENDER"], self.now["SIDEBAR_RENDER"]
        a, b = Track(self.old, self.old.function(fn)), Track(self.new, self.new.function(there))
        pairs = lined_up(a, b)
        after = {k: (to, regs) for k, to, regs in b.at_call}
        self.called(a, pairs, after)
        rows = [(k, regs) for k, to, regs in a.at_call if to == self.was["SIDEBAR_ROW"]]
        if len(rows) != 1:
            return "the old code makes more than one row"
        k, regs = rows[0]
        j = pairs.get(k)
        if j not in after or after[j][0] != self.now["SIDEBAR_ROW"]:
            return "the call that makes Log Out's row couldn't be lined up"
        out = regs.get(a.reg("out")), after[j][1].get(b.reg("out"))
        if any(not v or v[0] != "stack" for v in out):
            return "where Log Out's row goes isn't known"
        out = out[0][1], out[1][1]
        # the list of rows: every call that grows it, and what else uses it
        grown = set()
        for k, to, regs in a.at_call:
            if to == self.was["VEC_GROW"] and regs.get(a.reg(0)) == ("stack", out[0] + entries):
                j = pairs.get(k)
                if j in after and after[j][0] == self.now["VEC_GROW"]:
                    grown.add((k, after[j][1].get(b.reg(0))))
        slots = {v for _, v in grown}
        if len(grown) < 2 or len(slots) != 1 or None in slots or next(iter(slots))[0] != "stack":
            return "the calls that grow the list of rows don't agree"
        rows_now = slots.pop()[1]
        # the state: a pointer in the frame, and the byte behind it
        votes = Counter(
            b.through[pairs[k]]
            for k, v in a.through.items()
            if v == (out[0] + state, page) and pairs.get(k) in b.through
        )
        same = [(out[0], out[1]), (out[0] + entries, rows_now)]
        if len(votes) == 1 and sum(votes.values()) >= 2:
            ((slot, page_now),) = votes
            same.append((out[0] + state, slot))
            state_now = f"{slot:#x} - {out[1]:#x}"
        else:
            page_now, state_now = self.in_self(a, out[0] + state, page), "0"
            if page_now is None:
                return "the page's byte isn't proven"
            self.forms.append("state_is_self")
        for was, now in same:
            if not self.slot(a, b, pairs, was, now):
                return f"the frame's {was:#x} isn't used as {now:#x} is"
        self.logout(a, b, pairs)
        return {
            "state_page": f"{page_now:#x}",
            "logout_entries": f"{rows_now:#x} - {out[1]:#x}",
            "logout_state": state_now,
        }

    def in_self(self, a, slot, page):
        """The page's byte, if the state in that slot is the render's own `self`, which oncord's hook of it sees."""
        me = 1 if not self.old.arm else 0
        x = Track(self.old, a.fn, (me,))
        if not any(v == ("stack", slot) and k in x.kept_self for k, v in x.where.items()):
            return None
        y = Track(self.new, self.new.function(self.now["SIDEBAR_RENDER"]), (me,))
        pairs = lined_up(x, y)
        votes = Counter(y.uses[pairs[k]] for k, off in x.uses.items() if off == page and pairs.get(k) in y.uses)
        return next(iter(votes)) if len(votes) == 1 and votes.total() >= 2 else None

    def called(self, a, pairs, after):
        """Functions too small to be told apart, but the sidebar calls them at the same places."""
        for name in [n for n in self.items if n not in self.now and not n.endswith("_START")]:
            i = self.old.index(self.was[name])
            said = {after[pairs[k]][0] for k, to, _ in a.at_call if to == self.was[name] and pairs.get(k) in after}
            if i is None or len(said) != 1:
                continue
            j = self.new.index(there := said.pop()) if None not in said else None
            if j is not None and self.m.graph.a.hash[i] == self.m.graph.b.hash[j]:
                self.now[name] = there
                self.unproven.pop(name, None)

    def old_frame(self):
        text = blank(self.text(self.table))
        tail = text[text.rindex("}, 0x") + 3 :].split(",")
        return tuple(sum(number(x) for x in tail[n].replace("- ", "-").split()) for n in (2, 3, 5))

    @staticmethod
    def slot(a, b, pairs, was, now):
        """Do most instructions that use one use the other? The compiler may reuse a slot elsewhere."""
        votes = Counter(
            b.where[pairs[k]][1] for k, v in a.where.items() if v == ("stack", was) and pairs.get(k) in b.where
        )
        return bool(votes) and votes[now] >= 5 * (sum(votes.values()) - votes[now])

    def logout(self, a, b, pairs):
        """The Log Out step: checked in full, since it vouches for the frame."""
        m = re.search(r"\[SIDEBAR_LOGOUT\]\s*=\s*\{0x\w+,\s*(0x\w+)", self.text(self.table))
        first = a.fn.at.get(self.was["SIDEBAR_LOGOUT"] - a.fn.start)
        last = a.fn.at.get(self.was["SIDEBAR_LOGOUT"] - a.fn.start + int(m[1], 16))
        if first is None or last is None or first not in pairs or last not in pairs:
            self.unproven["SIDEBAR_LOGOUT"] = "its first or last instruction couldn't be lined up"
            return
        start, end = (b.fn.start + b.fn.ins[pairs[k]].off for k in (first, last))
        self.now["SIDEBAR_LOGOUT"], self.logout_size = start, end - start
        self.unproven.pop("SIDEBAR_LOGOUT", None)

    # hooked functions

    def hooks(self):
        """The first bytes of hooked functions, where they differ."""
        for fn, usual, call in self.hooked():
            if fn not in self.now or fn not in self.wanted():
                continue
            raw, why = self.porter.first(self.was[fn], self.now[fn], usual, call)
            if raw is None or len(raw) > 24:
                self.unproven[fn] = why or "its first instructions are too long for struct layout"
                del self.now[fn]
            elif raw != usual:
                self.starts[fn] = raw
        if len(self.starts) > 16:
            self.unproven["starts"] = f"{len(self.starts)} of them, and struct layout holds 16"

    def hooked(self):
        """[(function, its usual first bytes, is it hooked with hook_call)] on this system."""
        files = [self.root / PAGE_FILE[self.old.os], *sorted(self.root.glob("preload/ui/*.c"))]
        files += sorted(self.root.glob("plugins/*/native*.c"))
        text = {f: f.read_text(encoding="utf-8") for f in files}
        starts = {}
        for f in reversed(files):  # what the system's own table says comes first
            plain = blank(text[f])
            for m in re.finditer(r"static const uint8_t (\w+_START)\[\d+\] = (?=\{)", plain):
                starts[m[1]] = to_bytes(plain[m.end() : closing(plain, m.end())])
        out = {}
        for m in re.finditer(r"\bhook(_call)?_at\((\w+), (\w+_START)", "\n".join(text.values())):
            out[m[2]] = m[2], starts[m[3]], bool(m[1]) and not self.old.arm
        return list(out.values())

    def takes(self):
        """A function that takes other arguments than it did can't be called or hooked as before."""
        for name, now in list(self.now.items()):
            i, j = self.old.index(self.was[name]), self.new.index(now)
            if i is None or j is None:
                continue
            f, g = self.old.function(self.was[name]), self.new.function(now)
            was, is_ = (sum(self.taken(img, x), []) for img, x in ((self.old, f), (self.new, g)))
            if was == is_:
                continue
            form = FORMS.get(name)
            if form and self.moved(f, g, form[1]):
                self.forms.append(form[0])
                continue
            self.unproven[name] = f"it took {', '.join(was) or 'nothing'} and now takes {', '.join(is_) or 'nothing'}"
            del self.now[name]

    @staticmethod
    def taken(img, fn):
        return arguments(img, fn), [f"stack {n}" for n in on_stack(img, fn)]

    def moved(self, f, g, want):
        """Is each old argument of f where `want` says in g? {old: new}, counted without the result's place."""
        out = 0 if self.old.arm or f.start != self.was["SIDEBAR_RENDER"] else 1
        n_old = max(want) + 1 + out
        n_new = max(want.values()) + 1 + out
        a = [Track(self.old, f, (k,)) for k in range(n_old)]
        b = [Track(self.new, g, (k,)) for k in range(n_new)]
        x, y = Track(self.old, f, names=True), Track(self.new, g, names=True)
        pairs, known = lined_up(x, y), 0
        for k, to in want.items():
            score = [sum(1 for i, j in pairs.items() if i in a[k + out].uses and j in n.uses) for n in b]
            if not any(score):  # a value: the instructions that read it
                score = [self.read(pairs, x, y, k + out, n) for n in range(n_new)]
            if any(s >= score[to + out] for n, s in enumerate(score) if n != to + out and s):
                return False
            known += score[to + out] > 0
        return known >= 3

    @staticmethod
    def read(pairs, x, y, k, n):
        r, s = x.reg(k), y.reg(n)
        return sum(
            1
            for i, j in pairs.items()
            if {w for q, w in x.reads.get(i, ()) if q == r} & {w for q, w in y.reads.get(j, ()) if q == s}
        )

    # the entry

    def entry(self):
        """The lines of the build's entry, or None if a part is missing that every hook needs."""
        if any(n in self.unproven for n in [*FIELDS, "the sidebar's frame", "starts"]):
            return None
        rows = []
        for m in ROW.finditer(blank(self.text(self.table))):
            name, size = m[1], int(m[4], 16)
            if name not in self.wanted() or name not in self.now:
                continue
            at = self.now[name]
            if name == "SIDEBAR_LOGOUT":
                size = self.logout_size
            elif self.old.index(self.was[name]) is not None:
                b, c = self.old.bounds(self.was[name]), self.new.bounds(at)
                size = c[1] - c[0] if size >= b[1] - b[0] else min(size, c[1] - c[0])
            rows.append(f"        {f'[{name}]':17}= {{{at:#x}, {size:#x}, {fnv1a(self.new.read(at, size)):#018x}}},")
        f, x = self.frame, self.now
        tail = [f"{x.get(n, 0):#x}" for n in ("div_location", "icon_list")]
        tail += [f["state_page"], f["logout_entries"], f"{x.get('msg_vtable', 0):#x}", f["logout_state"]]
        tail += [f"{x.get('input_msg_vtable', 0):#x}", "0", "0", "0", "0"]
        lines = [f'    {{{{"{self.version}", {{', *rows, f"    }}, {', '.join(tail)}}},", "     {"]
        for name, v in self.layout.items():
            said = f"{{{', '.join(f'{n:#x}' for n in v)}}}" if isinstance(v, tuple) else f"{v:#x}"
            lines.append(f"        .{name} = {said},")
        lines += [f"        .{name} = 1," for name in self.forms]
        if self.starts:
            lines.append("        .starts = {")
            for fn, raw in sorted((n, r) for n, r in self.starts.items() if n in x):
                said = "; ".join(f"{i.name} {i.ops}".strip() for i in self.new.function(x[fn], x[fn] + len(raw)).ins)
                lines += [
                    f"            // {said}",
                    f"            {{{fn}, {len(raw)}, {{{', '.join(f'{b:#04x}' for b in raw)}}}}},",
                ]
            lines.append("        },")
        return "\n".join([*lines, "     }},"])

    def there(self):
        """The functions in the new build's entry in OTHER_FILE."""
        text = blank((self.root / OTHER_FILE).read_text(encoding="utf-8"))
        a, b = other_part(text, self.old.os)
        m = re.search(r'\{"' + re.escape(self.version) + '",', text[a:b])
        return set(re.findall(r"\[(\w+)\]", text[a + m.start() : closing(text, a + m.start())])) if m else set()

    def wanted(self):
        """What the pages need: the functions of the builds that are there already. And what the plugins do."""
        return {"icon_list", "msg_vtable", "input_msg_vtable", *FOR_PLUGINS} | set(
            re.findall(r"\[(\w+)\]", (self.root / OTHER_FILE).read_text(encoding="utf-8"))
        )


@cache
def alike(x, a, y, b, deep=4):
    """Do two functions do the same: the same code, and so in what they call? In one program their data has to be the
    same too."""
    if x is y and a == b:
        return True
    if x.index(a) is None or y.index(b) is None:
        if x is not y or None in (a, b) or x.read(a, 16) != y.read(b, 16):
            return False
        # a vtable: what drops it, its size and how it's aligned, and then its functions
        size, step = (int.from_bytes(x.read(a + n, 8), "little") for n in (8, 16))
        if size > 0x100000 or step not in (1, 2, 4, 8, 16, 32, 64):
            return True
        ours, theirs = ([z.pointer(t + n) for n in (24, 32, 40)] for z, t in ((x, a), (y, b)))
        return all(
            p == q or (deep and None not in (p, q) and alike(x, p, y, q, deep - 1))
            for p, q in zip(ours, theirs, strict=True)
        )
    f, g = x.function(a), y.function(b)
    if len(f.refs) != len(g.refs) or [(i.name, i.ops) for i in f.ins] != [(i.name, i.ops) for i in g.ins]:
        return False
    if x is not y:
        return True
    return all(
        deep
        and alike(x, x.resolve(r.target), y, y.resolve(s.target), deep - 1)
        or x.resolve(r.target) == y.resolve(s.target)
        for r, s in zip(f.refs, g.refs, strict=True)
    )


def proven(entry):
    """{field: value} of the struct layout in an entry's text."""
    out = {}
    for name, many, one in re.findall(r"\.(\w+) = (?:\{([^{}]*)\}|(0x\w+)),", entry):
        if name in FIELDS:
            out[name] = tuple(int(x, 16) for x in many.split(",")) if many else int(one, 16)
    return out


def fit(known_file, new_file, root, version=None, also=None):
    old, new = Binary(known_file), Binary(new_file)
    if old.os != new.os:
        raise SystemExit(f"KNOWN is for {old.os} and NEW for {new.os}")
    known = known_version(root, old)
    if not known:
        raise SystemExit("KNOWN is no build that oncord's table knows")
    return Other(root, Matcher(old, new), known, version or version_of(new) or "?", also).solve()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("known")
    p.add_argument("new")
    p.add_argument("--version")
    p.add_argument("--out", type=Path)
    p.add_argument("--also", type=Path, metavar="FILE", help="another system's entry of the same build")
    p.add_argument("--root", default=HERE.parent.parent, type=Path)
    a = p.parse_args()
    began = time.monotonic()
    o = fit(a.known, a.new, a.root, a.version, proven(a.also.read_text(encoding="utf-8")) if a.also else None)
    entry, wanted = o.entry(), o.wanted()
    if entry and a.out:
        a.out.write_text(entry + "\n", encoding="utf-8")
    elif entry:
        print(entry)
    if o.borrowed:
        print(f"\nAs in {a.also.name}, which the rest of the struct agrees with: {', '.join(o.borrowed)}")
    left = {n: why for n, why in o.unproven.items() if n in wanted or n not in o.was}
    print(f"\nNot proven ({len(left)})" + ("" if entry else ": no entry, its layout isn't complete"))
    for name, why in left.items():
        print(f"  {name}: {why}")
    print(f"\n{len(wanted & set(o.now))} of {len(wanted)} functions, {time.monotonic() - began:.0f} seconds")


if __name__ == "__main__":
    main()
