# SPDX-License-Identifier: GPL-3.0-or-later
"""Every Phoenix function the native code calls through at() is in each OS's build table, or only reached
behind a check.

A function missing from a table has address 0: calling it jumps to the start of Phoenix's image and crashes. This builds
the call graph of preload/ as each OS's compiler sees it and follows every at(NAME), except behind these checks:

    if (!have_looks()) return ...;        the looks: TEXT_STYLE .. APP_NOTIFY
    have_looks() ? A : B                  ... in A only
    if (!fits(B, X) || ...) return ...;   X (each one named)
    if (... && fits(B, X)) stmt;          X, in stmt
    for (int i = A; i < Z; i++) if (!fits(B, i)) ... return;   A .. Z-1
    need[] = {X, Y}; ... if (!fits(B, need[i])) ... return;     X, Y
    hook(at(X), ..., detour)              the detour runs with what covers the hook()
"""

import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
PRE = ROOT / "preload"

ENUM = re.findall(
    r"^\s+([A-Z][A-Z_0-9]*)\s*(?:=\s*\w+)?\s*,", (PRE / "core" / "build.h").read_text(encoding="utf-8"), re.M
)
ORDER = {}
for n in ENUM:  # NVIEW = LOGIN_FORM etc.: an alias keeps the place of what it names
    ORDER.setdefault(n, len(ORDER))
for alias, of in re.findall(
    r"^\s+([A-Z][A-Z_0-9]*)\s*=\s*([A-Z][A-Z_0-9]*)\s*,", (PRE / "core" / "build.h").read_text(encoding="utf-8"), re.M
):
    ORDER[alias] = ORDER[of]
    ORDER[of] = ORDER[alias]
BY_PLACE = {}
for n, i in ORDER.items():
    BY_PLACE.setdefault(i, set()).add(n)


def span(a, z):
    """The names from a up to (not with) z, in build.h's order."""
    out = set()
    for i in range(ORDER[a], ORDER[z]):
        out |= BY_PLACE.get(i, set())
    return out


LOOKS = span("TEXT_STYLE", "APP_NOTIFY")


def table(path, start=None):
    s = path.read_text(encoding="utf-8")
    if start:
        s = s[s.index(start) :]
    s = s[s.index("BUILDS[] = {") :]
    s = s[: s.index("\n};")]
    blocks = re.split(r'\{"[\d.]+", \{', s)[1:]
    return set.intersection(*[set(re.findall(r"\[(\w+)\]\s*=\s*\{0x", b)) for b in blocks])


def mac_table():
    s = (ROOT / "macos" / "native_builds.h").read_text(encoding="utf-8")
    return table(ROOT / "macos" / "native_builds.h", "#if defined(__aarch64__)") if "__aarch64__" in s else set()


OSES = {  # the macros each OS's build defines (Intel Macs aren't ported: native_mac.c stops first)
    "linux": (
        {"NATIVE_LINUX": 1, "NATIVE_WINDOWS": 0, "NATIVE_MAC": 0, "__APPLE__": 0, "_WIN32": 0, "__aarch64__": 0},
        table(PRE / "core" / "builds_linux.h"),
    ),
    "windows": (
        {"NATIVE_LINUX": 0, "NATIVE_WINDOWS": 1, "NATIVE_MAC": 0, "__APPLE__": 0, "_WIN32": 1, "__aarch64__": 0},
        table(ROOT / "windows" / "native_builds.h"),
    ),
    "macos": (
        {"NATIVE_LINUX": 0, "NATIVE_WINDOWS": 0, "NATIVE_MAC": 1, "__APPLE__": 1, "_WIN32": 0, "__aarch64__": 1},
        mac_table(),
    ),
}


def strip(s):
    """Comments and string/char literals blanked (same length, so positions stay)."""
    out, i, n = [], 0, len(s)
    while i < n:
        c = s[i]
        if s.startswith("//", i):
            j = s.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        elif s.startswith("/*", i):
            j = s.find("*/", i + 2) + 2
            out.append(re.sub(r"[^\n]", " ", s[i:j]))
            i = j
        elif c in "\"'":
            j = i + 1
            while j < n and s[j] != c:
                j += 2 if s[j] == "\\" else 1
            out.append(c + " " * (j - i - 1) + c)
            i = j + 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def condition(expr, defs):
    """An #if's value for these macros, or None when it asks about others."""
    e = re.sub(r"defined\s*\(\s*(\w+)\s*\)|defined\s+(\w+)", lambda m: "D_" + (m.group(1) or m.group(2)), expr)
    words = set(re.findall(r"[A-Za-z_]\w*", e))
    known = {w for w in words if w in defs or (w.startswith("D_") and w[2:] in defs)}
    if words - known - {"and", "or", "not"}:
        return None
    e = e.replace("&&", " and ").replace("||", " or ")
    e = re.sub(r"!(?!=)", " not ", e)
    env = {w: defs[w] for w in words if w in defs}
    env.update({w: defs[w[2:]] for w in words if w.startswith("D_")})
    try:
        return bool(eval(e, {"__builtins__": {}}, env))
    except SyntaxError:
        return None


def preprocess(text, defs):
    """Blank the lines an OS's build leaves out (#if blocks on these macros only)."""
    out, stack = [], []  # stack: (this branch kept, some branch already taken, known)
    for line in text.split("\n"):
        d = re.match(r"\s*#\s*(if|ifdef|ifndef|elif|else|endif)\b(.*)", line)
        live = all(k for k, _t, _kn in stack)
        if d:
            kw, rest = d.group(1), d.group(2).strip()
            if kw in ("if", "ifdef", "ifndef"):
                v = condition(rest if kw == "if" else ("defined " + rest), defs)
                if kw == "ifndef" and v is not None:
                    v = not v
                stack.append((True if v is None else v, bool(v), v is not None))
            elif kw == "elif":
                _k, taken, known = stack.pop()
                v = condition(rest, defs)
                if not known or v is None:
                    stack.append((True, True, False))
                else:
                    stack.append((not taken and v, taken or v, True))
            elif kw == "else":
                _k, taken, known = stack.pop()
                stack.append((True if not known else not taken, True, known))
            else:
                stack.pop()
            out.append("")
            continue
        out.append(line if live else "")
    return "\n".join(out)


def functions(text):
    """name -> (start of body, end of body), for top-level function definitions."""
    fns, depth, last = {}, 0, 0
    i = 0
    while i < len(text):
        c = text[i]
        if c == "{" and depth == 0:
            head = text[last:i].strip()
            head = re.sub(r"__attribute__\s*\(\(.*?\)\)\s*$", "", head, flags=re.S).strip()
            name = None
            if head.endswith(")") and "=" not in head and not head.startswith("#"):
                d, k = 0, len(head) - 1
                while k >= 0:
                    d += {")": 1, "(": -1}.get(head[k], 0)
                    if d == 0:
                        break
                    k -= 1
                m = re.search(r"(\w+)\s*$", head[:k])
                if m and m.group(1) not in ("if", "for", "while", "switch", "return", "sizeof"):
                    name = m.group(1)
            j, d = i + 1, 1
            while d and j < len(text):
                d += {"{": 1, "}": -1}.get(text[j], 0)
                j += 1
            if name:
                fns[name] = (i + 1, j - 1)
            i = last = j
            continue
        if c in ";}" and depth == 0:
            last = i + 1
        elif c == "\n" and text[last:i].lstrip().startswith("#"):
            last = i + 1  # a preprocessor line ends at its line's end
        i += 1
    return fns


def statement_end(s, i):
    """Where the statement starting at i ends (after its ';' or its block's '}')."""
    while i < len(s) and s[i].isspace():
        i += 1
    if s.startswith("{", i):
        d = 0
        for j in range(i, len(s)):
            d += {"{": 1, "}": -1}.get(s[j], 0)
            if d == 0:
                return j + 1
    d = 0
    for j in range(i, len(s)):
        d += {"(": 1, ")": -1, "{": 1, "}": -1}.get(s[j], 0)
        if s[j] == ";" and d <= 0:
            return j + 1
    return len(s)


def close_paren(s, i):
    d = 0
    for j in range(i, len(s)):
        d += {"(": 1, ")": -1}.get(s[j], 0)
        if d == 0:
            return j
    return len(s)


def guarded(body):
    """[(start, end, names)]: the parts of a body each check covers."""
    out = []
    end = len(body)

    def names_in(cond):
        got = set()
        if "have_looks()" in cond:
            got |= LOOKS
        got |= set(re.findall(r"fits\(B,\s*([A-Z][A-Z_0-9]*)\)", cond))
        return got

    for m in re.finditer(r"\bif\s*\(", body):
        cz = close_paren(body, m.end() - 1)
        cond = body[m.end() : cz]
        after = statement_end(body, cz + 1)
        stmt = body[cz + 1 : after]
        neg = set(re.findall(r"!\s*fits\(B,\s*([A-Z][A-Z_0-9]*)\)", cond)) | (
            LOOKS if "!have_looks()" in cond else set()
        )
        if neg and re.search(r"\breturn\b", stmt) and "&&" not in cond:
            out.append((after, end, neg))  # if (!check) return: the rest of the body
        pos = names_in(re.sub(r"!\s*(have_looks\(\)|fits\(B,\s*\w+\))", "", cond))
        if pos and "||" not in cond:
            out.append((cz + 1, after, pos))  # if (check) stmt: the statement
        if re.fullmatch(r"\s*!\s*fits\(B,\s*i\)\s*", cond) and re.search(r"\breturn\b", stmt):
            loop = list(
                re.finditer(r"for\s*\(\s*(?:int|size_t)\s+i\s*=\s*(\w+)\s*;\s*i\s*<\s*(\w+)\s*;", body[: m.start()])
            )
            if loop and loop[-1].group(1) in ORDER and loop[-1].group(2) in ORDER:
                out.append((after, end, span(loop[-1].group(1), loop[-1].group(2))))
        if re.fullmatch(r"\s*!\s*fits\(B,\s*need\[i\]\)\s*", cond) and re.search(r"\breturn\b", stmt):
            need = re.search(r"need\[\]\s*=\s*\{([^}]*)\}", body[: m.start()])
            if need:
                out.append((after, end, set(re.findall(r"[A-Z][A-Z_0-9]*", need.group(1)))))
    for m in re.finditer(r"have_looks\(\)\s*\?", body):  # have_looks() ? A : B
        d, j = 0, m.end()
        while j < len(body):
            c = body[j]
            if c in "([{":
                d += 1
            elif c in ")]}":
                d -= 1
                if d < 0:
                    break
            elif c == ":" and d == 0:
                break
            elif c == ";" and d == 0:
                break
            j += 1
        out.append((m.end(), j, LOOKS))
    return out


def macros(text):
    """name -> its body, for #define NAME(...) and #define NAME other_name."""
    out = {}
    for m in re.finditer(r"^\s*#\s*define\s+(\w+)(\([^)]*\))?\s+((?:.*\\\n)*.*)$", text, re.M):
        out[m.group(1)] = m.group(3).replace("\\\n", " ")
    return out


def analyse(defs, have):
    files = sorted(PRE.glob("**/*.c")) + sorted(PRE.glob("**/*.h"))
    text = "\n".join(preprocess(strip(f.read_text(encoding="utf-8")), defs) for f in files)
    mac = macros(text)
    fns = functions(text)

    def expand(s, seen=()):
        """at(NAME)s a piece of code reaches through macros, and the functions it calls."""
        ats = set(re.findall(r"\bat\(\s*([A-Z][A-Z_0-9]*)\s*\)", s))
        calls = set()
        for w in set(re.findall(r"\b([A-Za-z_]\w*)\s*\(", s)) | set(re.findall(r"\b([A-Za-z_]\w*)\b", s)):
            if w in mac and w not in seen and w != "at":
                a, c = expand(mac[w], seen + (w,))
                ats |= a
                calls |= c
            elif w in fns and re.search(r"\b" + w + r"\s*\(", s):
                calls.add(w)
        return ats, calls

    edges = {}  # function -> [(position, at-names, called functions)]
    for name, (b, e) in fns.items():
        body = text[b:e]
        parts = []
        for m in re.finditer(r"\b([A-Za-z_]\w*)\b(\s*\(\s*([A-Z][A-Z_0-9]*)\s*\))?", body):  # each word where it is
            w = m.group(1)
            if w == "at" and m.group(3):
                parts.append((m.start(), {m.group(3)}, set()))
            elif w in mac:
                a, c = expand(w)
                if a or c:
                    parts.append((m.start(), a, c - {name}))
            elif w in fns and w != name and re.match(r"\s*\(", body[m.end(1) :]):
                parts.append((m.start(), set(), {w}))
        edges[name] = (parts, guarded(body))

    need = {n: set() for n in fns}
    changed = True
    while changed:
        changed = False
        for name, (parts, guards) in edges.items():
            got = set()
            for pos, a, c in parts:
                cover = set().union(*[g for s, z, g in guards if s <= pos < z]) if guards else set()
                got |= (a | set().union(*[need[x] for x in c])) - cover
            if not got <= need[name]:
                need[name] |= got
                changed = True

    called = set()
    for parts, _g in edges.values():
        for _p, _a, c in parts:
            called |= c
    # detours: hook(at(X), ..., (void *)NAME) -> NAME runs only once that hook() ran
    hooked = {}
    for name, (b, e) in fns.items():
        body = text[b:e]
        guards = edges[name][1]
        for m in re.finditer(r"\bhook(?:_call)?\s*\(", body):
            args = body[m.end() : close_paren(body, m.end() - 1)]
            last = re.findall(r"(\w+)\s*$", args.strip())
            if not last:
                continue
            d = last[0]
            while d in mac and re.fullmatch(r"\w+", mac[d].strip()):
                d = mac[d].strip()
            if d in fns:
                cover = set().union(*[g for s, z, g in guards if s <= m.start() < z]) if guards else set()
                hooked.setdefault(d, []).append((name, cover))
    bad = []
    for name in fns:
        if name in called:
            continue
        ways = hooked.get(name) or [(None, set())]
        for via, cover in ways:
            miss = need[name] - cover - have
            if miss:
                bad.append((name, via, sorted(miss)))
    return bad


failed = 0
for os_name, (defs, have) in OSES.items():
    if not have:
        print(f"{os_name}: no build table here, skipped")
        continue
    bad = analyse(defs, have)
    for name, via, miss in bad:
        failed += 1
        print(
            f"FAIL {os_name}: {name}{' (hooked in ' + via + ')' if via else ''} reaches {', '.join(miss)},"
            f" not in {os_name}'s build table and not behind a check"
        )
    if not bad:
        print(f"ok {os_name}: every at() is in the table or behind a check")
sys.exit(1 if failed else 0)
