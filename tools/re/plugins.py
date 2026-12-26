# SPDX-License-Identifier: GPL-3.0-or-later
"""Fit native plugins to a Phoenix build whose structs differ from the known ones, such as Discord Canary's.

    python -I tools/re/plugins.py KNOWN NEW context_menu_api,silent_typing            # what's proven, what isn't
    python -I tools/re/plugins.py KNOWN NEW context_menu_api,silent_typing --write    # and add the entries that are

other.py does the same for oncord's own table, and comes first. A plugin gets its entry when all of this is proven:

    its functions       as in other.py, with the arguments they had. Only optional rows may be missing
    its numbers         every #define its code reaches (reach.py) is ours, or proven as NUMBERS says
    oncord's own table  the functions its code calls there are in the new build's entry

A number that is another one there is defined as NUMBER(usual, other): preload/core/layout.h.
A #define that isn't in NUMBERS or OURS counts as not proven, so a new one can't be forgotten.
"""

import argparse
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from match import EVIDENCE, NOT_FOUND, Place
from other import Other, fit
from proofs import COLOUR, ICON_SIZES, TOKEN, At, Beside, Proofs, Room
from reach import Code, value
from structs import Struct
from tables import ROW, Porter, Table, closing

# struct: (its size or more, [(function that takes one, its argument)]), the arguments as in structs.py
STRUCTS = {
    "message menu": (0x100, [("MM_BUILD", 1)]),  # what the message's menu is built from
    "search menu": (0x200, [("FSC_BUILD", 1)]),
    "file button": (0x58, [("AFN_APPEND", 2)]),
    "style": (0x280, [("PD_STYLE_DEBUG", 0), ("HM_NODE_STYLE", "back")]),
    "tooltip": (0x108, [("CB_TIP", 3)]),
    "bar": (0x40, [("CB_PART", 2)]),
    "icon": (0x78, [("ICON_RENDER", 1)]),
    "window": (0x6000, [("CP_DISPATCH", 0), ("CB_FOCUS", 0), ("CURRENT_VIEW", 0), ("PAINT_QUAD", 0)]),
    "event": (0x60, [("CP_DISPATCH", 1), ("CP_DROP", 0)]),
    "row": (0x300, [("CP_ROW", 0)]),
}
RETURNS = {"MM_BUILD", "FSC_BUILD", "AFN_APPEND", "CB_TIP", "CB_PART", "ICON_RENDER"}  # a struct

MENU = ("CM_ROWS", "CM_PROPS", "CM_WITH_ID", "CM_WITH_ICON", "CM_GROW", "CM_CORE", "CM_SUBNEW")
BY = {
    MENU: "ME_ITEM ME_PROPS_AT ME_PROPS_SIZE ME_ID_AT ME_CLICK_AT ME_TAG_ACTION ME_TAG_SEPARATOR ME_TAG_SUBMENU "
    "ME_SUB_BUILDER_AT ME_SUB_KIND_AT ME_SUB_KIND ME_SUB_PROPS_AT",
    ("CM_SROWS", "CM_SNEW", "CM_SGROW"): "CM_SITEM CM_SSEPARATOR CM_ROW_ID",
    ("CMD_SUBMENU_FLAG",): "CM_SUBMENU_AT",
    ("CM_VIEWER",): "VIEWER_PICTURES",
    "message menu": "MM_IN_TEXT MM_IN_EMOJI MM_IN_CHANNEL MM_IN_MESSAGE MM_IN_PICTURE",
    "search menu": "FSC_IN_CHANNEL FSC_IN_MESSAGE",
    ("AFN_APPEND",): "AFN_BUTTON AFN_BAR",
    "file button": "AFN_B_ID AFN_B_TIP AFN_B_CLICK AFN_B_ICON",
    ("LQ_TIP",): "LQ_PHOENIX_TIPS",
    ("NODE_FLEX",): "CR_S_DISPLAY",
    ("FLEX_1",): "CR_S_GROW",
    ("FLEX_NONE",): "CR_S_SHRINK",
    ("FLEX_ROW",): "CR_S_DIRECTION",
    ("FLEX_WRAP",): "CR_S_WRAP",
    ("NODE_GAP",): "CR_S_GAP",
    ("ITEMS_CENTER",): "CR_S_ALIGN_ITEMS",
    ("JUSTIFY_CENTER",): "CB_S_JUSTIFY",
    ("ROUNDED",): "CB_S_RADII",
    ("SIZE",): "CB_S_SIZE",
    ("CB_NEW",): "CB_HOVER CB_STYLE_LEN CB_CHILDREN CB_CLICK",
    ("BG",): "CB_S_BACKGROUND",
    "style": "CB_S_POSITION",
    ("DIV_NEW", "DIV_FLEX", "DIV_INTO_ANY"): "CB_DIV_CHILDREN CB_INTER_STYLE",
    Beside(0x448): "CB_INTER_ID BX_ID_AT",
    "tooltip": "CB_TIP_KIND CB_TIP_KIND2 CB_TIP_BYTE CB_TIP_BYTE2 CB_TIP_FLAG",
    Room("tooltip"): "CB_TIP_OPTIONS",
    ICON_SIZES: "CB_ICON_20",
    "bar": "CB_P_WRITE CB_P_NARROW",
    "icon": "ICON_IMAGE ICON_TINTED ICON_COLOUR ICON_SIZE ICON_KIND ICON_SCALE ICON_NAME",
    TOKEN: "CB_T_TILE CB_T_ICON CB_T_ICON_ON",
    COLOUR: "MB_MUTED",
    "window": "CB_WINDOW_FOCUS",
    At("CURRENT_VIEW", 8): "MB_VIEWS_AT BX_VIEWS_AT RCE_VIEWS_AT QR_STACK",
    At("MB_BOUNDS"): "RD_BOUNDS_AT PN_BOUNDS_AT",
    ("CP_DROP",): "CP_TAG_KEY_DOWN CP_TAG_MOUSE_DOWN CP_TAG_MOUSE_UP CP_TAG_MOUSE_MOVE",
    "event": "CP_KEY_PTR CP_KEY_LEN CP_KEY_CTRL CP_KEY_ALT CP_KEY_SHIFT CP_KEY_PLATFORM CP_KEY_HELD CP_MOUSE_AT "
    "CP_MOUSE_CLICKS CP_MOUSE_BUTTON CP_MOUSE_CTRL CP_MOUSE_SHIFT CP_MOUSE_PLATFORM CP_MOUSE_END",
    ("CP_TOOLBAR",): "CP_PROPS_ID CP_PROPS_EDIT CP_PROPS_REPLY",
    "row": "CP_ROW_RC CP_ROW_VT",
    At("MB_UNDER"): "MB_ROW_MESSAGE",
    ("FEF_DROP",): "FEF_ROW",
    At("MB_BUTTON"): "MB_MSG_TAG MB_MSG_BAR",
}
NUMBERS = {name: how for how, names in BY.items() for name in names.split()}
ONLY_WITH = {"VIEWER_PICTURES": "CM_VIEWER"}  # only used by a plugin that has this row
# numbers of oncord's own: sizes of its lists and buffers, times, tags. And what its pages use, which other.py proves.
OURS = set(
    "ME_MAX ME_SLOTS ME_TARGET ME_ROW_MAX LQ_MAX_EXTRA AFN_FILES CB_MAX CB_VIEWS CB_HANDLE CB_SETTLE_MS CB_ROOM "
    "ICON_LEN CB_TAKEN CB_TAKEN_NARROW CP_HANDLE CP_MAX_CBS CP_SCAN CP_SHUT CP_DOUBLE_MS CP_HAVE_STUB CR_MAX_TABLES MB_AROUND "
    "MB_BARS MB_EACH MB_KIND MB_MAX MB_REST MB_ROWS RD_MAX_AFTER RD_MAX_TICKS RD_NO_TIMEOUT RD_TICK_MS "
    "FEF_MAX FEF_WANT MM_EMOJI_NONE ENTRY_CLICK ENTRY_ID ENTRY_NAME PAGE_PHOENIX THEME_COLOURS".split()
)


class Plugins(Proofs):
    def __init__(self, other):
        self.o, self.m = other, other.m
        self.old, self.new, self.p = other.old, other.new, other.porter
        self.code = Code(other.root, self.old.os)
        self.found, self.proofs, self.structs, self.kept, self.sizes = {}, {}, {}, {}, {}
        self.rows = {}  # name -> (address, size) in the known build, of every plugin
        for f in sorted(other.root.glob("plugins/*/native.addr.h")):
            path = f.relative_to(other.root).as_posix()
            for a, b in self.p.regions(path) if "struct native_build" in self.p.load(path)[1] else ():
                for m in ROW.finditer(self.p.plain[path][slice(*(self.p.entry(path, a, b) or (0, 0)))]):
                    self.rows.setdefault(m[1], (int(m[2], 16), int(m[4], 16)))
        self.rows |= {n: (a, 0) for n, a in other.was.items() if n not in self.rows}
        self.usual_place, self.p.place = self.p.place, self.place
        usual = self.p.doubt
        self.p.doubt = lambda t, name, old, size, p: self.sizes.get(old) or usual(t, name, old, size, p)

    def place(self, addr, size=0):
        """Porter.place, and then every other way to find it."""
        if (addr, size) not in self.found:
            p = self.usual_place(addr, size)
            if p.kind == NOT_FOUND:
                p = self.search(addr, size) or p
            if p.addr is not None and (there := self.o.sure(addr, p.addr)) != p.addr:
                why = "one of the copies of its code, but not which" if there is None else "the copy that does the same"
                p = Place(NOT_FOUND if there is None else EVIDENCE, there, why, (), False, ())
            self.found[addr, size] = p
        return self.found[addr, size]

    def search(self, addr, size):
        if self.old.index(addr) is not None:
            there, why = self.o.look(addr)
            if there is None and (there := self.o.copy(addr)) is not None:
                why = "a copy of the same code"
        elif self.old.is_code(addr):
            there, now, why = self.o.inside(addr, size) or self.said(addr, size) or (None, 0, "")
            self.sizes[addr] = now
        elif addr == self.o.was["token_names"]:
            there, why = self.names_now(addr), "the only list with the same names"
        else:
            there, _, why = self.o.data(addr, size) or (None, 0, "")
        return None if there is None else Place(EVIDENCE, there, why, (), False, ())

    def said(self, addr, size):
        """A piece whose number the C code already has two of, found with the other one."""
        for how, names in BY.items():
            if isinstance(how, At) and self.rows.get(how.row) == (addr, size):
                text = self.code.defined[names.split()[0]][0]
                usual, other = value(text)
                if usual != other and (got := self.written(addr, size, usual, other)):
                    return *got, "the only instructions that do the same"
        return None

    def struct(self, name):
        if name not in self.structs:
            size, seeds = STRUCTS[name]
            at = [
                (self.rows[f][0], a - (self.old.arm and f in RETURNS) if isinstance(a, int) else a)
                for f, a in seeds
                if f in self.rows
            ]
            self.structs[name] = Struct(self.m, at, size)
        return self.structs[name]

    # a plugin

    def table(self, folder):
        """Its table, also if the new build has an entry already: then it's only looked at again."""
        for t in self.p.tables:
            if Path(t.path).parent.name == folder:
                return t
        path = f"plugins/{folder}/native.addr.h"
        for a, b in self.p.regions(path):
            if span := self.p.entry(path, a, b):
                self.p.tables.append(Table(folder, path, *span))
                return self.p.tables[-1]
        return None

    def solve(self, folder):
        """What isn't proven: [(name, why)]. Then its table is ready to be written."""
        t = self.table(folder)
        if t is None:
            return [("table", "none for the known build on this system")]
        t.items, t.edits, t.doubts = [], [], []
        self.p.solve_part(t)
        bad = self.functions(t, folder)
        reached = self.code.reach(self.p.root / "plugins" / folder)
        for name, texts in sorted(reached.items()):
            if name in OURS or len(texts) != 1 or (both := value(texts[0])) is None:
                continue
            if name in ONLY_WITH and ONLY_WITH[name] not in {i.name for i in t.items}:
                continue
            usual, other = both
            got, why = self.number(NUMBERS[name], usual) if name in NUMBERS else (None, "not in NUMBERS or OURS")
            self.proofs[name] = got, why
            if got is None:
                bad.append((name, why))
            elif got != other:
                bad.append((name, f"it's {got:#x} now, so NUMBER({usual:#x}, {got:#x}): {why}"))
        words = {w for texts in reached.values() for x in texts for w in re.findall(r"\b[A-Z][A-Z0-9_]+\b", x)}
        there = self.o.there()
        bad += [(n, "not in the new build's entry of oncord's own table") for n in sorted(words & self.own() - there)]
        return bad

    def functions(self, t, folder):
        """Leaves out what the plugin can do without. Returns what it can't."""
        optional = self.optional(folder)
        lost = {i.name.removeprefix("START of ") for i in t.items if i.place.kind == NOT_FOUND}
        for i in t.items:
            if i.name in self.rows and i.name not in lost and not self.takes_the_same(i):
                lost.add(i.name)
        lines = self.p.text[t.path][t.start : t.end]
        for name in lost & optional:
            for m in reversed(list(re.finditer(rf"\n[ \t]*\[{name}\][^\n]*", lines))):
                a = t.start + m.start() - t.start
                t.edits = [e for e in t.edits if not a <= e.start < m.end()]
                t.edits.append(type(t.edits[0])(a, m.end(), ""))
        self.left_out = sorted(lost & optional)
        t.items = [i for i in t.items if i.name.removeprefix("START of ") not in lost & optional]
        why = {i.name: i.place.why for i in t.items}
        return [
            (n, why.get(f"START of {n}") or why.get(n) or "it takes other arguments now")
            for n in sorted(lost - optional)
        ]

    def takes_the_same(self, item):
        i, j = self.old.index(item.old), self.new.index(item.place.addr)
        if i is None or j is None:
            return i is None
        f, g = self.old.function(item.old), self.new.function(item.place.addr)
        return Other.taken(self.old, f) == Other.taken(self.new, g)

    def optional(self, folder):
        """The rows after the ones that NATIVE_PLUGIN says a plugin needs."""
        text = "\n".join(p for v in self.code.reach(self.p.root / "plugins" / folder).values() for p in v)
        out = set()
        for m in re.finditer(r"enum\s*\{([^}]*)\}", text):
            names, after = m[1].split(","), False
            for n in names:
                w = re.match(r"\s*(\w+)(?:\s*=\s*(\w+))?", n)
                if w and re.search(r"_N(FN|DATA)$", w[2] or "") and after:
                    out.add(w[1])
                elif w and re.search(r"_N(FN|DATA)$", w[1]):
                    after = True
                elif w and after:
                    out.add(w[1])
        return out

    def own(self):
        text = (self.p.root / "preload/core/build.h").read_text(encoding="utf-8")
        return set(re.findall(r"^    ([A-Z][A-Z0-9_]+),", text, re.M))

    def write(self, folder):
        """Adds the entry, last in this system's list."""
        t = self.table(folder)
        if any(self.p.has(t.path, a, b) for a, b in self.p.regions(t.path)):
            return False
        path = self.p.root / t.path
        text, new = path.read_text(encoding="utf-8"), Porter.new_entry(self.p, t)
        if text != self.p.text[t.path]:
            raise SystemExit(f"{t.path} was changed in the meantime")
        for a, b in self.p.regions(t.path):
            if a <= t.start < b:
                plain = self.p.plain[t.path]
                ends = [closing(plain, a + m.start()) + 1 for m in re.finditer(r'\{"[\d.]+",', plain[a:b])]
        end = max(ends) + len(re.match(r",?[^\n]*", text[max(ends) :])[0])
        path.write_text(f"{text[:end]}\n    {new},{text[end:]}", encoding="utf-8", newline="\n")
        return True


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("known")
    p.add_argument("new")
    p.add_argument("plugins", help="their folders, with commas")
    p.add_argument("--version")
    p.add_argument("--write", action="store_true")
    p.add_argument("--root", default=HERE.parent.parent, type=Path)
    a = p.parse_args()
    began = time.monotonic()
    run(fit(a.known, a.new, a.root, a.version), a.plugins.split(","), a.write)
    print(f"\n{time.monotonic() - began:.0f} seconds")


def run(other, folders, write=False):
    todo = Plugins(other)
    for folder in folders:
        bad = todo.solve(folder)
        written = not bad and write and todo.write(folder)
        print(f"{folder}: " + ("not proven" if bad else "proven" + (", written" if written else "")))
        for name, why in bad:
            print(f"    {name}: {why}")
        if not bad and todo.left_out:
            print(f"    without {', '.join(todo.left_out)}, which it can do without")
    return todo


if __name__ == "__main__":
    main()
