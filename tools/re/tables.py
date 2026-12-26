# SPDX-License-Identifier: GPL-3.0-or-later
"""oncord's address tables: reads one build's entries, works out the next build's, and adds them (see
port.py).
A new entry is a copy of the old one's text with other numbers, without comments that name an old address.
"""

import re
import struct
from collections import namedtuple
from pathlib import Path

from binary import fnv1a
from match import NOT_FOUND, Place

HEX = r"0x[0-9a-fA-F]+"
ROW = re.compile(rf"\[(\w+)\]\s*=\s*\{{({HEX}),(\s*)({HEX}),(\s*)({HEX})\}}")
TRIPLE = re.compile(rf"\{{({HEX}),(\s*)({HEX}),(\s*)({HEX})\}}")
OS_MACRO = {"linux": "NATIVE_LINUX", "windows": "NATIVE_WINDOWS", "mac": "NATIVE_MAC"}
PAGE_FILE = {
    "linux": "preload/core/builds_linux.h",
    "windows": "windows/native_builds.h",
    "mac": "macos/native_builds.h",
}
TITLE_FILE = {**PAGE_FILE, "windows": "windows/native_win.h"}
# lists of one address per build outside those tables: (plugin, file, name of the list, OSes)
LISTS = (
    ("PlatformIndicators, the Friends rows", "plugins/platform_indicators/native.c", "FRIEND_PATCHES", OS_MACRO),
    ("WhoReacted, the pill's closure", "plugins/who_reacted/native.c", "PILL_CLOSURES", OS_MACRO),
    ("oncord, the search text's other vtable", "macos/native_builds.h", "INPUT_MSG_TWINS", ("mac",)),
)
OS_LINES = {
    "linux": r"^#else$",
    "windows": r"^#if defined\(_WIN32\)$",
    "mac": r"^#(?:el)?if defined\(__APPLE__\)(?: && defined\(__aarch64__\))?$|^#if defined\(__aarch64__\)$",
}
OTHER_FILE = "preload/core/builds_canary.h"  # the build whose structs differ
# struct build's fields after the functions (preload/core/build.h)
FIELDS = "div_location icon_list state_page logout_entries msg_vtable logout_state input_msg_vtable token_names ntokens tokens_fnv themes"
ADDRESSES = {"div_location", "icon_list", "msg_vtable", "input_msg_vtable", "token_names", "themes"}
# the page's START arrays that aren't named after their function
START_OF = {"ROW": "SIDEBAR_ROW", "NAME": "NAME_RENDER"}

Item = namedtuple("Item", "name old place")
Edit = namedtuple("Edit", "start end text")


def blank(text):
    """The text with its comments blanked out, every character still at its place."""
    return re.sub(r"//[^\n]*|/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group()), text, flags=re.S)


def closing(text, at):
    pairs = {"(": ")", "{": "}"}
    up, down, depth = text[at], pairs[text[at]], 0
    for i in range(at, len(text)):
        depth += (text[i] == up) - (text[i] == down)
        if not depth:
            return i
    raise ValueError("a bracket that doesn't close")


def to_bytes(args):
    out = b""
    for word, byte in re.findall(rf"(?:A64|W)\(({HEX})\)|({HEX})", args):
        out += struct.pack("<I", int(word, 16)) if word else bytes([int(byte, 16)])
    return out


def to_text(raw, arm, macro="A64"):
    if arm:
        return ", ".join(f"{macro}(0x{w:08x})" for w in struct.unpack(f"<{len(raw) // 4}I", raw))
    return ", ".join(f"0x{x:02x}" for x in raw)


class Table:
    """One plugin's entry (or a part of oncord's own) for one build, and what becomes of it in the next."""

    def __init__(self, name, path, start=0, end=0):
        self.name, self.path, self.start, self.end = name, path, start, end
        self.items = []  # every address in it, with the Place it went to
        self.edits = []  # changes to the entry's text
        self.doubts = []  # found, but a person has to look before it's used
        self.parts = [self]

    @property
    def missing(self):
        return [i for p in self.parts for i in p.items if i.place.kind == NOT_FOUND]

    @property
    def state(self):
        return "missing" if self.missing else "check" if any(p.doubts for p in self.parts) else "ready"


def other_part(text, os_name):
    """Where this OS's part of OTHER_FILE is."""
    marks = {"windows": "#if defined(_WIN32)", "mac": "#elif defined(__APPLE__)", "linux": "#else"}
    start = text.index(marks[os_name])
    return start, text.index("\n#e", start)


def other_version(root, os_name):
    text = (Path(root) / OTHER_FILE).read_text(encoding="utf-8")
    start, end = other_part(text, os_name)
    return re.search(r'\{"([\d.]+)"', text[start:end])[1]


class Porter:
    def __init__(self, root, matcher, version, new_version):
        self.root, self.m, self.old, self.new = Path(root), matcher, matcher.old, matcher.new
        self.version, self.new_version = version, new_version
        self.os = self.old.os
        self.text, self.plain = {}, {}
        self.tables = []
        self.places = {}

    def load(self, path):
        if path not in self.text:
            self.text[path] = (self.root / path).read_text(encoding="utf-8")
            self.plain[path] = blank(self.text[path])
        return self.text[path], self.plain[path]

    def regions(self, path):
        """The parts of a native.addr.h for this OS, as (start, end)."""
        _, plain = self.load(path)
        marks = list(re.finditer(r"^#(if|elif|else|endif|ifndef)\b(.*)$", plain, re.M))
        out = []
        for a, b in zip(marks, marks[1:], strict=False):
            if a.group(1) in ("if", "elif") and a.group(2).strip() == OS_MACRO[self.os]:
                out.append((a.end(), b.start()))
        return out

    def entry(self, path, start, end, version=None):
        """(start, end) of the build's {"version", ...} there, or None."""
        _, plain = self.load(path)
        m = re.search(r'\{"' + re.escape(version or self.version) + '",', plain[start:end])
        return (start + m.start(), closing(plain, start + m.start()) + 1) if m else None

    def has(self, path, start, end):
        """Is the new build's entry there already?"""
        return (
            self.new_version not in (None, self.version) and self.entry(path, start, end, self.new_version) is not None
        )

    def collect(self):
        """Finds this OS's tables that have no entry for the new build yet: self.tables."""
        self.page()
        found = [
            self.root.glob(g) for g in ("plugins/*/native.addr.h", "plugins/*/native.*.c", "preload/native/*.addr.h")
        ]
        for path in sorted(p for paths in found for p in paths):
            rel = path.relative_to(self.root).as_posix()
            if "struct native_build" not in self.load(rel)[1]:
                continue
            own = path.parent / "native.c"  # a table that plugins share has none
            code = own.read_text(encoding="utf-8") if own.exists() else ""
            named = re.search(r'NATIVE_(?:PATCH_)?PLUGIN\(\w+,\s*"(\w+)"', code)
            name = named.group(1) if named else f"{path.parent.name}/{path.name}"
            for a, b in self.regions(rel):
                span = self.entry(rel, a, b)
                if span and not self.has(rel, a, b):
                    self.tables.append(Table(name, rel, *span))
        for name, path, array, systems in LISTS:
            if self.os in systems and (self.root / path).exists():
                span = self.listed(path, array)
                if span and not self.has(
                    path, span[0], self.plain[path].index("#" if len(systems) > 1 else "};", span[1])
                ):
                    self.tables.append(Table(name, path, *span))

    def listed(self, path, array):
        """This OS's entry in one of LISTS."""
        _, plain = self.load(path)
        for m in re.finditer(OS_LINES[self.os], plain, re.M):
            stop = re.compile(r"^#(if|else|elif|endif)", re.M).search(plain, m.end())
            part = plain[m.end() : stop.start() if stop else len(plain)]
            before = plain[: m.start()]
            inside = f" {array}[]" in part
            # the list opens in this OS's part, or just before the #if around its rows
            if inside or (f" {array}[]" in before and "};" not in before[before.index(f" {array}[]") :]):
                span = self.entry(path, m.end() + (part.index(f" {array}[]") if inside else 0), m.end() + len(part))
                if span:
                    return span
        return None

    def page(self):
        if self.version == other_version(self.root, self.os):
            start, end = other_part(self.load(OTHER_FILE)[1], self.os)
            head = Table("oncord", OTHER_FILE, *self.entry(OTHER_FILE, start, end))
            plain = self.load(TITLE_FILE[self.os])[1]
            title = self.entry(TITLE_FILE[self.os], plain.index(" PAGE_NAMES[]"), len(plain))
            head.parts = [head, Table("oncord", TITLE_FILE[self.os], *title)] if title else [head]
            self.tables.append(head)
            return
        path = PAGE_FILE[self.os]
        _, plain = self.load(path)
        at = plain.index(" BUILDS[]")
        if self.has(path, at, plain.index("\n};", at)):
            return
        head = Table("oncord", path, *self.entry(path, at, len(plain)))
        _, plain = self.load(TITLE_FILE[self.os])
        at = plain.index(" PAGE_NAMES[]")
        title = Table("oncord", TITLE_FILE[self.os], *self.entry(TITLE_FILE[self.os], at, len(plain)))
        head.parts = [head, title]
        if self.has(title.path, at, plain.index("\n};", at)):
            head.parts.pop()
        self.tables.append(head)

    def addresses(self):
        """(code, data) every table names: what to look up in one go."""
        code, data = set(), set()
        for part in [p for t in self.tables for p in t.parts]:
            text = self.plain[part.path][part.start : part.end]
            for x in re.findall(HEX, text):
                s = self.old.section_of(int(x, 16)) if len(x) > 5 else None
                if s and s.code:
                    code.add(int(x, 16))
                elif s:
                    data |= {int(x, 16), int(x, 16) - 8}
        return code, data

    def fixed(self, path):
        """#defines and arrays with addresses in the program: one value for every build, which nothing checks. A
        number with a suffix (0xc4c9ceu) is a colour or the like, not an address."""
        _, plain = self.load(path)
        found = list(re.finditer(r"^#define (\w+)[ \t]+(\S.*)$", plain, re.M))
        found += re.finditer(r"^static const \w+ (\w+)\[\w*\] = \{([^{}]*)\};", plain, re.M)
        for m in found:
            for x in re.findall(rf"{HEX}\b", m.group(2)):
                if int(x, 16) >= 0x100000 and self.old.section_of(int(x, 16)):
                    yield m.group(1), int(x, 16)
                    break

    def place(self, addr, size=0):
        key = (addr, size)
        if key not in self.places:
            s = self.old.section_of(addr)
            if s and s.code:
                self.places[key] = self.m.code(addr, max(size, 1))
            elif s and size:
                self.places[key] = self.m.data(addr, size)
            else:
                self.places[key] = self.m.any(addr)
        return self.places[key]

    def solve(self):
        code, data = self.addresses()
        starts = {b[0] for b in map(self.old.bounds, code) if b}
        self.m.prepare(starts)
        self.m.need_sites(data)
        for _ in range(2):  # what the first turn finds can help the second
            for s in sorted(starts):
                self.m.function(s, again=True)
        for t in self.tables:
            for p in t.parts:
                self.solve_part(p)

    def solve_part(self, t):
        plain = self.plain[t.path][t.start : t.end]
        listed = next((array for name, path, array, _ in LISTS if (name, path) == (t.name, t.path)), None)
        if listed == "FRIEND_PATCHES":
            self.patches(t, plain, r"(0x[0-9a-f]+), \d+, (?=\{)", ("", ""))
        elif listed:
            self.single(t, listed, TRIPLE.search(plain))
        else:
            for m in ROW.finditer(plain):
                self.row(t, m)
            for m in re.finditer(r"\[(\w+)\]\s*=\s*START(?=\()", plain):
                self.start(t, plain, m)
            self.patches(t, plain, rf"\{{({HEX}),\s*(?=FROM\()", ("FROM", "TO"))
            for name, old in self.fixed(t.path):
                if name not in {i.name for i in t.items}:
                    why = "a value that every build shares, so a new entry would use the old address"
                    t.items.append(Item(name, old, Place(NOT_FOUND, None, why, near=self.shared(old))))
        if t.name == "oncord":
            if ROW.search(plain):
                self.fields(t, plain)
                self.page_starts(t)
            else:
                self.title(t, plain)

    def row(self, t, m):
        name, old, size = m.group(1), int(m.group(2), 16), int(m.group(4), 16)
        p = self.place(old, 0 if self.old.index(old) is not None else size)
        t.items.append(Item(name, old, p))
        if p.kind == NOT_FOUND:
            return
        size = self.doubt(t, name, old, size, p)
        t.edits.append(Edit(m.start(2), m.end(6), self.numbers(p.addr, size, m)))

    def shared(self, old):
        p = self.place(old)
        return p.near if p.kind == NOT_FOUND else ((p.addr, p.why),)

    def single(self, t, name, m):
        """A list's {addr, len, fnv}."""
        old, size = int(m.group(1), 16), int(m.group(3), 16)
        p = self.place(old, size)
        t.items.append(Item(name, old, p))
        if p.kind != NOT_FOUND:
            t.edits.append(
                Edit(m.start(1), m.end(5), f"{p.addr:#x}, {size:#x}, 0x{fnv1a(self.new.read(p.addr, size)):016x}")
            )

    def numbers(self, addr, size, m):
        def pad(old, gap, new):
            return " " * max(len(old) + len(gap) - len(new), 1 if gap else 0)

        a, n = f"{addr:#x}", f"{size:#x}"
        digits = f"0x{fnv1a(self.new.read(addr, size)):016x}"
        return f"{a},{pad(m.group(2), m.group(3), a)}{n},{pad(m.group(4), m.group(5), n)}{digits}"

    def doubt(self, t, name, old, size, p):
        """Notes what a person should check. Returns the size the new entry has."""
        for note in p.notes:
            t.doubts.append(f"{name}: {note}")
        b = self.old.bounds(old) if self.old.is_code(old) else None
        f = b and self.m.function(b[0]) if b and self.old.index(b[0]) is not None else None
        if not f or not f.changed or p.kind == NOT_FOUND:
            return size
        changes = self.m.changes(b[0])
        moved = changes.offsets()
        if moved:
            said = ", ".join(f"{x:#x} -> {y:#x}" if y is not None else f"{x:#x} gone" for x, y in moved[:6])
            t.doubts.append(f"{name}: struct offsets in its code changed: {said}{', ...' if len(moved) > 6 else ''}")
            header = self.plain[t.path]
            for x, _y in moved:
                for d in re.findall(rf"^#define (\w+)\s+{x:#x}\b", header, re.M) if x > 0xF else ():
                    t.doubts.append(f"{name}: {d} is {x:#x}, one of those that changed")
        if size > 0x40:
            whole = old + size == b[1]
            piece = self.old.function(old, old + size)
            if not self.m.same(self.new, piece, [p.addr]):
                t.doubts.append(
                    f"{name}: oncord checks {'all' if whole else f'{size:#x} bytes'} of its code, and that changed"
                )
            if whole and old == b[0]:
                size = self.new.bounds(p.addr)[1] - p.addr
        return size

    def start(self, t, plain, m):
        """START(...): the first instructions, which a hook moves."""
        name, close = m.group(1), closing(plain, m.end())
        item = next((i for i in t.items if i.name == name), None)
        if item is None or item.place.kind == NOT_FOUND:
            return
        old = to_bytes(plain[m.end() : close])
        raw, why = self.first(item.old, item.place.addr, old)
        if raw is None:
            t.items.append(
                Item(
                    f"START of {name}", item.old, Place(NOT_FOUND, None, why, near=((item.place.addr, "the function"),))
                )
            )
        elif raw != old:
            t.edits.append(Edit(m.end() + 1, close, to_text(raw, self.new.arm)))
            line = self.text[t.path].find("\n", t.start + close) - t.start
            comment = self.text[t.path].find("//", t.start + close, t.start + line) - t.start
            if comment > 0:
                said = "; ".join(
                    f"{i.name} {i.ops}".strip()
                    for i in self.new.function(item.place.addr, item.place.addr + len(raw)).ins
                )
                t.edits.append(Edit(comment, line, "// " + said))

    def first(self, at, there, old, call=None):
        """The bytes a hook of the new function moves, or (None, why not)."""
        if self.new.read(there, len(old)) == old:
            return old, ""
        call = len(old) < 14 if call is None else call  # hook_call(): up to the first call, which it makes again
        ins = self.new.function(there, there + 48).ins
        size = 0
        for i in ins:
            if self.new.arm:
                if size == 16:
                    break
                stuck = (
                    re.match(r"(b|bl|br|blr|ret|cb|tb|adr)", i.name)
                    and not i.name.startswith("bf")
                    or "@" in i.ops
                    or "~" in i.ops
                )
            else:
                if i.name == "call" and call and size + i.size >= 14:
                    break
                if size >= 14 and not call:
                    break
                stuck = i.name == "call" or i.name[0] == "j" or i.name in ("ret", ".byte", "int3") or "@" in i.ops
            if stuck:
                return None, f"its first instructions can't be moved ({i.name} {i.ops})"
            size += i.size
        return self.new.read(there, size), ""

    def patches(self, t, plain, pattern, words):
        for m in re.finditer(pattern, plain):
            at = int(m.group(1), 16)
            a = m.end() + len(words[0])
            b = closing(plain, a)
            c = plain.index(words[1] + ("(" if words[1] else "{"), b) + len(words[1])
            d = closing(plain, c)
            before, after = to_bytes(plain[a:b]), to_bytes(plain[c:d])
            p = self.place(at, len(before))
            name = f"patch at {at:#x}"
            if p.kind != NOT_FOUND:
                got = self.within(before, after, at, p.addr, t)
                if got is None:
                    got = self.found_there(before, at, p.addr), self.moved(after, at, p.addr, t)
                if got[0] is None:
                    p = Place(
                        NOT_FOUND, None, "the bytes there aren't the ones to change", near=((p.addr, "the patch"),)
                    )
                elif got[1] is None:
                    p = Place(NOT_FOUND, None, "what it should point at wasn't found", near=((p.addr, "the patch"),))
                else:
                    width = len(m.group(1)) + len(re.match(r",\s*", plain[m.end(1) :]).group())
                    gap = " " * max(1, width - len(f"{p.addr:#x}") - 1) if words[0] else " "
                    after_address = m.end(1) + 1 + len(re.match(r"\s*", plain[m.end(1) + 1 :]).group())
                    t.edits.append(Edit(m.start(1), after_address, f"{p.addr:#x},{gap}"))
                    word = "A64" if "A64(" in plain[a:d] else None
                    t.edits.append(Edit(a + 1, b, to_text(got[0], word)))
                    t.edits.append(Edit(c + 1, d, to_text(got[1], word)))
                    self.doubt(t, name, at, 0, p)
            t.items.append(Item(name, at, p))

    def within(self, before, after, at, there, t):
        """(before, after) of a patch that cuts into an address, as only the function around it can tell: one that
        the patch keeps is the new code's, an x86-64 one that it replaces is where that thing is now. None if no
        address is in it."""
        b = self.old.bounds(at)
        if b is None or self.old.index(b[0]) is None:
            return None
        fn, off = self.old.function(*b), at - b[0]
        now = self.new.read(there, len(before))
        refs = [r for r in fn.refs if r.at < off + len(before) and off < r.at + 4]
        if not refs or len(now) != len(before) != len(after):
            return None
        out, free = bytearray(after), bytearray(len(before))
        for r in refs:
            k = r.at - off
            if k < 0 or k + 4 > len(before):
                return None
            target = self.new.target(there - off, r)
            if target is None or self.m.alike(r.target, self.new, target) is False:
                return None, None
            if before[k : k + 4] == after[k : k + 4]:
                out[k : k + 4] = now[k : k + 4]
            elif r.kind == "rel":
                thing = at + k + r.extra + struct.unpack_from("<i", after, k)[0]
                p = next((i.place for i in t.items if i.old == thing), None) or self.place(thing)
                if p.kind == NOT_FOUND:
                    return now, None
                struct.pack_into("<i", out, k, p.addr - (there + k + r.extra))
            else:
                return None
            free[k : k + 4] = b"\1" * 4
        if any(x != y and not f for x, y, f in zip(before, now, free, strict=True)):
            return None, None
        return now, bytes(out)

    def found_there(self, code, at, there):
        """The new bytes at `there` if they're the same instructions, using the same things. Else None."""
        old = self.snippet(code, at)
        for r in old.refs:
            target = self.new.target(there, r)
            same = target is not None and self.m.alike(r.target, self.new, target)
            if same is False or (same is None and self.old.is_code(r.target)):
                if target is None or self.place(r.target).addr != target:
                    return None
        return self.new.read(there, len(code)) if self.m.same(self.new, old, [there]) else None

    def moved(self, code, at, there, t):
        """The same instructions for another place: what they point at has moved too. None if that isn't
        known."""
        out = bytearray(code)
        for r in self.snippet(code, at).refs:
            p = next((i.place for i in t.items if i.old == r.target), None) or self.place(r.target)
            if p.kind == NOT_FOUND:
                return None
            if r.kind == "rel":
                far = p.addr - (there + r.at + r.extra)
                if not -(1 << 31) <= far < 1 << 31:
                    return None
                out[r.at : r.at + 4] = struct.pack("<i", far)
            elif r.kind == "b26":
                far = (p.addr - there - r.at) // 4
                if not -(1 << 25) <= far < 1 << 25:
                    return None
                (w,) = struct.unpack_from("<I", code, r.at)
                struct.pack_into("<I", out, r.at, w & 0xFC000000 | far & 0x3FFFFFF)
            elif p.addr - r.target != there - at:
                return None
        return bytes(out)

    def snippet(self, code, at):
        return (self.old._arm if self.old.arm else self.old._x86)(at, code)

    # what only oncord's own table has

    def fields(self, t, plain):
        at = closing(plain, plain.index("{", 1)) + 1
        values, pos = [], at + 1
        for piece in plain[at + 1 : -1].split(","):
            first = pos + len(piece) - len(piece.lstrip())
            values.append((first, first + len(piece.strip()), piece.strip()))
            pos += len(piece) + 1
        for name, (a, b, value) in zip(FIELDS.split(), values, strict=True):
            if name in ADDRESSES:
                old = int(value, 16)
                p = self.place(old)
                t.items.append(Item(name, old, p))
                if p.kind != NOT_FOUND:
                    t.edits.append(Edit(a, b, f"{p.addr:#x}"))
                    if name != "icon_list" and name != "themes":  # those lists may grow
                        t.doubts += [f"{name}: {n}" for n in p.notes]
            elif name == "ntokens":
                count = int(value)
            elif name == "tokens_fnv":
                p = next(i for i in t.items if i.name == "token_names").place
                if p.kind != NOT_FOUND and self.token_hash(p.addr, count) != int(value, 16):
                    t.doubts.append("token_names: the colour tokens changed: ntokens and tokens_fnv need new values")
        # state_page, logout_entries and logout_state are offsets SIDEBAR_RENDER and SIDEBAR_LOGOUT use
        f = self.m.function(next(i.old for i in t.items if i.name == "SIDEBAR_RENDER"))
        if f.kind == NOT_FOUND or f.changed:
            t.doubts.append(
                "state_page, logout_entries, logout_state: the sidebar's render changed, so look them up again"
            )

    def token_hash(self, addr, count):
        names = b""
        for k in range(count):
            p = self.new.pointer(addr + 16 * k)
            size = self.new.read(addr + 16 * k + 8, 8)
            if p is None or len(size) < 8 or struct.unpack("<Q", size)[0] > 200:
                return None
            names += self.new.read(p, struct.unpack("<Q", size)[0]) + b"\n"
        return fnv1a(names)

    def page_starts(self, t):
        """The page's START arrays: one for each function, used for every build."""
        for m in re.finditer(r"static const uint8_t (\w+)_START\[\d+\] = (?=\{)", self.plain[t.path]):
            name = START_OF.get(m.group(1), m.group(1))
            item = next((i for i in t.items if i.name == name), None)
            if item is None or item.place.kind == NOT_FOUND:
                continue
            old = to_bytes(self.plain[t.path][m.end() : closing(self.plain[t.path], m.end())])
            if self.new.read(item.place.addr, len(old)) != old:
                raw, why = self.first(item.old, item.place.addr, old)
                why = why or f"every build shares {m.group(1)}_START, and here it's {to_text(raw, self.new.arm, 'W')}"
                p = Place(NOT_FOUND, None, why, near=((item.place.addr, "the function"),))
                t.items.append(Item(f"{m.group(1)}_START", item.old, p))

    def title(self, t, plain):
        """The page title's site: {addr, len, fnv}, and on Windows the text's address."""
        m = re.search(TRIPLE.pattern + rf"(?:, ({HEX}))?", plain)
        self.single(t, "page title site", m)
        if m.group(6):
            text = int(m.group(6), 16)
            q = self.place(text)
            if q.kind != NOT_FOUND and self.new.read(q.addr, 7) != self.old.read(text, 7):
                q = Place(NOT_FOUND, None, "another text is there")
            t.items.append(Item("page title text", text, q))
            if q.kind != NOT_FOUND:
                t.edits.append(Edit(m.start(6), m.end(6), f"{q.addr:#x}"))

    def new_entry(self, t):
        """The new build's entry, from the old one's text."""
        old = self.text[t.path][t.start : t.end]
        out, at = "", 0
        for e in sorted(t.edits):
            out += old[at : e.start] + e.text
            at = e.end
        out += old[at:]
        out = out.replace(f'"{self.version}"', f'"{self.new_version}"', 1)
        lines = []
        for line in out.split("\n"):
            code, slashes, comment = line.partition("//")
            if slashes and re.search(r"\b0x[0-9a-fA-F]{6,}\b|\b20\d\d-\d\d-\d\d\b", comment):
                line = code.rstrip()
                if not line:
                    continue
            lines.append(line)
        return "\n".join(lines)

    def write(self, accept=()):
        """Adds the entries of every table that's ready (or in `accept` and complete). Returns their names."""
        edits, done = {}, []
        for t in self.tables:
            if t.state == "missing" or (t.state == "check" and t.name not in accept):
                continue
            done.append(t.name)
            for p in t.parts:
                text = self.text[p.path]
                end = p.end + len(re.match(r",?[^\n]*", text[p.end :]).group())
                indent = re.search(r"[ \t]*$", text[: p.start]).group()
                edits.setdefault(p.path, []).append(Edit(end, end, f"\n{indent}{self.new_entry(p)},"))
        for path in edits:
            if (self.root / path).read_text(encoding="utf-8") != self.text[path]:
                raise SystemExit(f"{path} changed while this ran, so nothing was written: run it again")
        for path, todo in edits.items():
            text = self.text[path]
            for e in sorted(set(todo), reverse=True):
                text = text[: e.start] + e.text + text[e.end :]
            (self.root / path).write_text(text, encoding="utf-8", newline="\n")
        return done
