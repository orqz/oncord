# SPDX-License-Identifier: GPL-3.0-or-later
"""What a native plugin's C code reaches in its own files and the shared ones: the numbers (#define) it uses, and the
functions of oncord's own table (see plugins.py)."""

import re
from pathlib import Path

from tables import blank

SHARED = ("preload/native/*.h", "preload/ui/*.[ch]", "preload/core/state.c", "preload/core/theme.h")
TRUE = {
    "linux": {"NATIVE_LINUX", "__linux__", "defined(__linux__)", "!defined(_WIN32)"},
    "windows": {"NATIVE_WINDOWS", "_WIN32", "defined(_WIN32)"},
    "mac": {"NATIVE_MAC", "__APPLE__", "defined(__APPLE__)", "!defined(_WIN32)"},
}
NAMES = {x.lstrip("!") for names in TRUE.values() for x in names}


def for_system(text, os_name):
    """The code without what's only for other systems."""
    out, stack = [], []  # each #if: [is this part in, was one in already, do we know]
    for line in text.replace("\\\n", " ").split("\n"):
        m = re.match(r"\s*#\s*(ifdef|ifndef|if|elif|else|endif)\b\s*(.*?)\s*$", line)
        if not m:
            if all(s[0] for s in stack):
                out.append(line)
            continue
        kind, what = m[1], m[2]
        if kind == "endif":
            stack.pop()
        elif kind == "else":
            s = stack[-1]
            s[0] = True if not s[2] else not s[1]
        else:
            parts = [p.strip() for p in what.split("||")]
            known = all(p.lstrip("!") in NAMES for p in parts)
            yes = (
                any(p in TRUE[os_name] or p[0] == "!" and p[1:] not in TRUE[os_name] for p in parts) if known else True
            )
            if kind == "ifndef":
                yes = not yes if known else True
            if kind == "elif":
                s = stack[-1]
                s[0] = yes and not (s[1] and s[2])
                s[1], s[2] = s[1] or yes, s[2] and known
            else:
                stack.append([yes, yes, known])
    return "\n".join(out)


def pieces(text):
    """The file's definitions: [({its names}, its text)]."""
    out, depth, start, k = [], 0, 0, 0
    rest = []
    for line in text.split("\n"):
        m = re.match(r"\s*#\s*define\s+(\w+)(.*)", line)
        if m:
            out.append(({m[1]}, m[2]))
        rest.append("" if line.lstrip().startswith("#") else line)
    text = "\n".join(rest)
    while k < len(text):
        c = text[k]
        depth += (c in "{([") - (c in "})]")
        k += 1
        if depth == 0 and (c == ";" or (c == "}" and re.match(r"\s*\n", text[k:]))):
            piece = text[start:k]
            start = k
            out.append((names(piece), piece))
    return out


def names(piece):
    """What a definition defines."""
    if "__asm__(" in piece[:12] or "__asm__(" in piece.lstrip()[:12]:
        return {n.lstrip("_") for n in re.findall(r'"(\w+):\\n"', piece)}
    if m := re.match(r"\s*THREAD_VAR\(.*, (\w+)\)", piece):
        return {m[1]}
    top, depth = "", 0
    for c in piece:
        depth -= c in "})]"
        top += c if depth == 0 or (c in "({[" and depth == 0) else ""
        depth += c in "({["
    found = set(re.findall(r"(\w+)\s*(?=[(\[=;,])", top))
    found |= set(re.findall(r"\(\s*(?:CP_ABI\s*)?\*\s*(?:const\s+)?(\w+)", piece[:200]))
    if re.match(r"\s*(?:typedef\s+|static\s+(?:const\s+)?)*enum\b", piece):
        found |= set(re.findall(r"[{,]\s*(\w+)", piece))
    return found - {"static", "sizeof", "__attribute__", "aligned", "used", "unused", "noinline", "void", "THREAD_VAR"}


def used(name, by, pieces_):
    """Does this piece mean the thing of that name? A function has to be called or handed on: a variable can have the
    same name."""
    if not all(re.search(rf"\b{name}\s*\([^;=]*\)\s*(?:\{{|;$)", p) and "=" not in p.split("(")[0] for p in pieces_):
        return True
    return bool(re.search(rf"\b{name}\s*\(|[(,=&?:]\s*(?:\([\w ]*\*\)\s*)?{name}\s*[,);:]", by))


class Code:
    def __init__(self, root, os_name):
        self.root, self.os = Path(root), os_name
        self.defined = {}
        for g in SHARED:
            for f in sorted(self.root.glob(g)):
                self.add(f)

    def add(self, f, into=None):
        into = self.defined if into is None else into
        for found, piece in pieces(for_system(blank(f.read_text(encoding="utf-8")), self.os)):
            for name in found:
                into.setdefault(name, []).append(piece)

    def reach(self, folder):
        """{name: its text} of everything the plugin in this folder can get to."""
        own, todo, seen = {}, [], {}
        for f in sorted(folder.glob("native*.[ch]")):
            text = for_system(blank(f.read_text(encoding="utf-8")), self.os)
            if f.name.endswith(".addr.h"):
                text = text[: text.index("struct native_build")]
            for found, piece in pieces(text):
                for name in found:
                    own.setdefault(name, []).append(piece)
                if f.name.endswith(".c"):
                    todo.append(piece)
        while todo:
            by = todo.pop()
            for word in set(re.findall(r"[A-Za-z_]\w*", by)):
                if word not in seen and (found := own.get(word) or self.defined.get(word)) and used(word, by, found):
                    seen[word] = found
                    todo += found
        return seen


def value(text):
    """(the number a #define stands for, what it is in the build of builds_canary.h), or None."""
    one, text = r"(-?(?:0x[0-9a-fA-F]+|\d+))[uUlL]*", text.strip()
    m = re.fullmatch(rf"NUMBER\({one}, {one}\)", text) or re.fullmatch(rf"\(?{one}\)?", text)
    return m and (int(m[1], 0), int(m[m.lastindex], 0))
