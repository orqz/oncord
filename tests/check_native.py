# SPDX-License-Identifier: GPL-3.0-or-later
"""Does oncord's native code fit a Phoenix binary of any OS? For checking a new Phoenix before starting it:
.venv/bin/python tests/check_native.py [path to discord-phoenix]"""

import glob
import mmap
import os
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = "\n".join(
    (ROOT / "preload" / f).read_text(encoding="utf-8")
    for f in ("core/build.h", "core/builds_linux.h", "oncord_native.c")
    if (ROOT / "preload" / f).exists()
)
MAC_SRC = (ROOT / "macos" / "native_builds.h").read_text(encoding="utf-8")
WIN_SRC = (ROOT / "windows" / "native_builds.h").read_text(encoding="utf-8")
NATIVE = ROOT / "preload" / "native"
ENTRY = r"\[(\w+)\]\s*=\s*\{(0x[0-9a-f]+),\s*(0x[0-9a-f]+),\s*(0x[0-9a-f]+)\}"


# {"version", { [NAME] = {addr, len, fnv}, ... }, ...}
def builds(src):
    found = [(v, re.findall(ENTRY, body)) for v, body in re.findall(r'\{"([\d.]+)", \{(.*?)\n    \}', src, re.S)]
    return [(v, rows) for v, rows in found if rows]  # the page title's list looks the same, without rows


BUILDS = builds(SRC)
# the build whose structs differ: only oncord's Settings pages
OTHER = builds((ROOT / "preload" / "core" / "builds_canary.h").read_text(encoding="utf-8"))
OTHER = dict(zip(("windows", "mac", "linux"), OTHER, strict=True))
MAC_BUILDS = builds(MAC_SRC)
WIN_BUILDS = builds(WIN_SRC)
# arm64: the first 4 instructions of each hooked function, and the page title site
MAC_STARTS = {
    name: [int(w, 16) for w in re.findall(r"W\((0x[0-9a-f]+)\)", body)]
    for name, body in re.findall(r"static const uint8_t (\w+)_START\[16\] = \{.*?\n(.*?)\};", MAC_SRC, re.S)
}
MAC_STARTS["SIDEBAR_ROW"] = MAC_STARTS.pop("ROW")
MAC_STARTS["NAME_RENDER"] = MAC_STARTS.pop("NAME")
MAC_STARTS["SIDEBAR_RENDER"] = MAC_STARTS.pop("SIDEBAR")
MAC_SITES = dict(re.findall(r'\{"([\d.]+)", \{(0x[0-9a-f]+, 0x[0-9a-f]+, 0x[0-9a-f]+)\}\}', MAC_SRC))
# as install_* in oncord_native.c checks it
VIEWS = re.findall(r"^\s*(\w+),", re.search(r"enum \{.*?\n\s*(PHX_RENDER,.*?)NVIEW", SRC, re.S).group(1), re.M)
# ONCORD_NATIVE_SHOWCASE draws a page in the sign-in form's place
SHOWCASE = re.findall(
    r"^\s*(\w+)(?: = NVIEW)?,", re.search(r"enum \{.*?\n\s*NVIEW,(.*?)NALL", SRC, re.S).group(1), re.M
)
MENU = {"SIDEBAR_ROW", "SIDEBAR_LOGOUT", "VEC_GROW"}
FEATURES = {  # the sets of functions that turn each on (any one will do)
    "native page + oncord category": [set(VIEWS) | {"TRANSLATE", "RUST_ALLOC", "PAGE_SELECTED", "THEME"} | MENU],
    "device icons (PlatformIndicators)": [
        {"NAME_RENDER", "NAME_VIEW", "ICON_RENDER", "THEME", "DIV_NEW", "DIV_FLEX", "CHILDREN_PUSH", "DIV_INTO_ANY"}
    ],
    "showcase (test aid)": [set(SHOWCASE)],
}


def fnv1a(b):
    h = 0xCBF29CE484222325
    for x in b:
        h = ((h ^ x) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


def elf_loads(m):
    (phoff,) = struct.unpack_from("<Q", m, 0x20)
    phentsize, phnum = struct.unpack_from("<HH", m, 0x36)
    loads = []
    for i in range(phnum):
        t, _fl, off, va, _pa, fsz, _msz, _al = struct.unpack_from("<IIQQQQQQ", m, phoff + i * phentsize)
        if t == 1:
            loads.append((va, off, fsz))
    return loads


def macho_loads(m):
    """The arm64 program's segments."""
    start = 0
    if m[:4] == b"\xca\xfe\xba\xbe":
        (n,) = struct.unpack_from(">I", m, 4)
        slices = [struct.unpack_from(">IIII", m, 8 + 20 * i) for i in range(n)]
        start = next(off for cpu, _sub, off, _sz in slices if cpu == 0x0100000C)
    (ncmds,) = struct.unpack_from("<I", m, start + 16)
    off, loads = start + 32, []
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", m, off)
        if cmd == 0x19:  # LC_SEGMENT_64
            va, _vs, fo, fs = struct.unpack_from("<QQQQ", m, off + 24)
            loads.append((va, start + fo, fs))
        off += size
    return loads


def pe_loads(m):
    """Discord.exe's sections, by RVA (the tables' addresses)."""
    (nt,) = struct.unpack_from("<I", m, 0x3C)
    nsec, optsz = struct.unpack_from("<H", m, nt + 6)[0], struct.unpack_from("<H", m, nt + 20)[0]
    sec = nt + 24 + optsz
    out = []
    for i in range(nsec):
        vsz, va, rsz, raw = struct.unpack_from("<IIII", m, sec + 40 * i + 8)
        out.append((va, raw, min(vsz, rsz)))
    return out


def _args(text, start):
    depth = 0
    for i in range(start, len(text)):
        depth += {"(": 1, ")": -1}.get(text[i], 0)
        if depth == 0:
            return text[start + 1 : i]
    raise ValueError("unbalanced parentheses")


def c_bytes(args):
    """0x.. bytes and A64(0x..) words."""
    out = b""
    for tok in re.findall(r"A64\((0x[0-9a-fA-F]+)\)|(0x[0-9a-fA-F]+)", args):
        out += struct.pack("<I", int(tok[0], 16)) if tok[0] else bytes([int(tok[1], 16)])
    return out


def _part(block, name):
    m = re.search(r"\." + name + r"\s*=\s*\{", block)
    if not m:
        return ""
    depth, i = 0, m.end() - 1
    for j in range(i, len(block)):
        depth += {"{": 1, "}": -1}.get(block[j], 0)
        if depth == 0:
            return block[i + 1 : j]
    raise ValueError("unbalanced braces")


def table_text(stem):
    """The plugin's own table, or the shared one (preload/native/*.addr.h) that it includes."""
    addr = (NATIVE.parent.parent / "plugins" / stem / "native.addr.h").read_text(encoding="utf-8")
    shared = re.search(r'^#include "\.\./\.\./preload/native/(\w+\.addr\.h)"', addr, re.M)
    return (NATIVE / shared.group(1)).read_text(encoding="utf-8") if shared else addr


def whole_text(path, seen):
    """With our own headers in their places, each once."""
    path = path.resolve()
    if path in seen or not path.exists():
        return ""
    seen.add(path)
    text = path.read_text(encoding="utf-8")
    return re.sub(r'^#include "([^"]+)".*$', lambda m: whole_text(path.parent / m[1], seen), text, flags=re.M)


def enum_numbers(text):
    """{name: its number}, also of each #define that is only a number."""
    known = {k: int(v, 0) for k, v in re.findall(r"^#define (\w+) (0x[0-9a-f]+|[1-9]\d*|0)\s*(?://.*)?$", text, re.M)}
    for body in re.findall(r"\benum(?: \w+)? \{(.*?)\}", re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S), re.S):
        n = -1
        for item in filter(None, (x.strip() for x in body.split(","))):
            name, _, value = (x.strip() for x in item.partition("="))
            n = eval(value, {}, known) if value else n + 1
            known[name] = n
    return known


def table_of(text):
    """{"linux"|"windows"|"mac": {version: table}} of a list of native_builds. "away": the rows marked NOT_HERE."""
    out = {}
    sections = re.split(r"^#(?:el)?if NATIVE_(LINUX|WINDOWS|MAC)\b.*$", text, flags=re.M)
    for osname, body in zip(sections[1::2], sections[2::2], strict=False):
        body = body.split("\n#endif")[0]
        tables = {}
        for blk in re.split(r'(?=\{"[\d.]+",)', body)[1:]:
            version = re.match(r'\{"([\d.]+)"', blk).group(1)
            t = {"fn": {}, "data": {}, "start": {}, "patch": []}
            for part in ("fn", "data"):
                for name, a, n, h in re.findall(
                    r"\[(\w+)\]\s*=\s*\{(0x[0-9a-fA-F]+),\s*(0x[0-9a-fA-F]+),\s*(0x[0-9a-fA-F]+)\}",
                    _part(blk, part),
                ):
                    t[part][name] = (int(a, 16), int(n, 16), int(h, 16))
            t["away"] = set(re.findall(r"\[(\w+)\]\s*=\s*NOT_HERE\b", _part(blk, "fn")))
            st = _part(blk, "start")
            for m in re.finditer(r"\[(\w+)\]\s*=\s*START\(", st):
                t["start"][m.group(1)] = c_bytes(_args(st, m.end() - 1))
            pt = _part(blk, "patch")
            for m in re.finditer(r"\{(0x[0-9a-fA-F]+),\s*FROM\(", pt):
                frm = _args(pt, m.end() - 1)
                k = pt.index("TO(", m.end() + len(frm))
                t["patch"].append((int(m.group(1), 16), c_bytes(frm), c_bytes(_args(pt, k + 2))))
            tables[version] = t
        out[osname.lower()] = tables
    return out


REGISTERED = re.compile(r'NATIVE_(?:PATCH_)?PLUGIN\((\w+),\s*"(\w+)",\s*(\w+),\s*(\w+),\s*(\w+),\s*(?:\w+|"[^"]*")\);')


def native_plugins():
    """{file stem: {"name", "var", "code", "addr", "os": table_of(), "all": every registration}}, in the order of
    preload/native/plugins.list. A registration: {"name", "var", "os", "fn", "data"}, the last two the names of the
    rows that native_misfit() (preload/native/plugins.h) wants in each table: those below nfn and ndata."""
    listed = re.findall(
        r'^#include "\.\./\.\./plugins/(\w+)/native\.c"', (NATIVE / "plugins.list").read_text(encoding="utf-8"), re.M
    )
    out = {}
    for stem in listed:
        path = NATIVE.parent.parent / "plugins" / stem / "native.c"
        code, text = path.read_text(encoding="utf-8"), whole_text(path, set())
        numbers = enum_numbers(text)
        every = []
        for var, name, builds, nfn, ndata in REGISTERED.findall(code):
            table = table_of(re.search(rf"\bnative_build {builds}\[\] = \{{(.*?)\n\}};", text, re.S).group(1))
            r = {"name": name, "var": var, "os": table}
            for part, below in (("fn", nfn), ("data", ndata)):
                below = int(below) if below.isdigit() else numbers[below]
                rows = {n for tables in table.values() for t in tables.values() for n in (*t[part], *t["away"])}
                used = {numbers[n]: n for n in rows if n in numbers}
                r[part] = [used.get(i, f"{i}, which no system has") for i in range(below)]
            every.append(r)
        first = every[0] if every else {"name": None, "var": None}
        addr = table_text(stem)
        out[stem] = {
            "name": first["name"],
            "var": first["var"],
            "code": code,
            "addr": addr,
            "os": table_of(addr),
            "all": every,
        }
    return out


def misfit(p, t, read=None):
    """By the rules of native_misfit(). Without `read` only what the table itself says."""
    bad = [f"function {n} has no row" for n in p["fn"] if n not in t["fn"] and n not in t["away"]]
    bad += [f"data {n} has no row" for n in p["data"] if n not in t["data"]]
    bad += [f"start of {n}" for n, b in t["start"].items() if n not in t["fn"] or len(b) > t["fn"][n][1]]
    bad += [f"patch at {a:#x}" for a, frm, to in t["patch"] if not frm or len(frm) != len(to)]
    if read:
        bad += [f"function {n}" for n, (a, ln, h) in t["fn"].items() if fnv1a(read(a, ln)) != h]
        bad += [f"data {n}" for n, (a, ln, h) in t["data"].items() if fnv1a(read(a, ln)) != h]
        bad += [f"start of {n}" for n, b in t["start"].items() if n in t["fn"] and read(t["fn"][n][0], len(b)) != b]
        bad += [f"patch at {a:#x}" for a, frm, _to in t["patch"] if read(a, len(frm)) != frm]
    return bad


LISTS = (  # per build, outside the tables: (what, file, the C array's name)
    ("the reaction pill's closure", "plugins/who_reacted/native.c", "PILL_CLOSURES"),
    ("the Friends rows' patch", "plugins/platform_indicators/native.c", "FRIEND_PATCHES"),
    ("the search text's other vtable", "macos/native_builds.h", "INPUT_MSG_TWINS"),
)


def seen_by(osname, src):
    """Only the OS's own macros are looked at."""
    on = {"linux": (), "windows": ("_WIN32",), "mac": ("__APPLE__", "__aarch64__")}[osname]
    out, stack = [], []  # stack: [is this branch in, was any branch in]
    for line in src.split("\n"):
        m = re.match(r"\s*#\s*(if|ifdef|ifndef|elif|else|endif)\b(.*)", line)
        if not m:
            if all(now for now, _ in stack):
                out.append(line)
            continue
        word, cond = m.groups()
        if word == "endif":
            stack.pop()
            continue
        names = re.findall(r"defined\((\w+)\)", cond)
        ours = names and all(n in ("_WIN32", "__APPLE__", "__aarch64__") for n in names)
        yes = word == "else" or not ours or all(n in on for n in names)
        if word.startswith("if"):
            stack.append([yes, yes])
        else:
            stack[-1] = [yes and not stack[-1][1], yes or stack[-1][1]]
    return "\n".join(out)


def lists(osname, version):
    """The version's entry in each of LISTS: (what, address, length, fnv or bytes)."""
    out = []
    for what, path, array in LISTS:
        if path.startswith("macos/") and osname != "mac":
            continue
        src = seen_by(osname, (ROOT / path).read_text(encoding="utf-8"))
        body = re.search(rf" {array}\[\] = \{{(.*?)\n\}};", src, re.S).group(1)
        for v, row in re.findall(r'\{"([\d.]+)", (.*)\},', body):
            n = [int(x, 16) for x in re.findall(r"0x[0-9a-f]+", row)]
            if v == version and array == "FRIEND_PATCHES":
                size = int(re.search(r", (\d+), \{", row).group(1))
                out.append((what, n[0], size, bytes(n[1 : 1 + size])))
            elif v == version:
                out.append((what, *n))
    return out


def check_lists(osname, version, read):
    ok = True
    for what, addr, size, want in lists(osname, version):
        got = read(addr, size)
        good = got == want if isinstance(want, bytes) else fnv1a(got) == want
        ok &= good
        print(f"{'ok ' if good else 'BAD'} {what:20} {hex(addr)}")
    return ok


def check_plugins(osname, version, read, out=print):
    """As native_plugins_check() does."""
    ok = True
    for p in (p for file in native_plugins().values() for p in file["all"]):
        t = p["os"].get(osname, {}).get(version)
        if t is None:
            out(f"   {p['name']}: not ported to {version} on {osname}")
            continue
        bad = misfit(p, t, read)
        ok &= not bad
        out(
            f"{'ok ' if not bad else 'BAD'} {p['name']}: "
            + (
                ", ".join(bad)
                or f"{len(t['fn'])} functions, {len(t['data'])} data, {len(t['start'])} hooks, {len(t['patch'])} patches fit"
            )
        )
    return ok


def main(exe):
    print(exe)
    with open(exe, "rb") as f:
        m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        mac = m[:4] in (b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe")
        win = m[:2] == b"MZ"
        loads = macho_loads(m) if mac else pe_loads(m) if win else elf_loads(m)

        def read(va, n):
            for v, o, sz in loads:
                if v <= va and va + n <= v + sz:
                    return m[o + va - v : o + va - v + n]
            return b""

        fits = None
        for version, table in MAC_BUILDS if mac else WIN_BUILDS if win else BUILDS:
            good = {
                name: fnv1a(read(int(addr, 16), int(length, 16))) == int(want, 16) for name, addr, length, want in table
            }
            if all(good.values()):
                fits = version
                print(f"Phoenix {version}:")
                for name, addr, _l, _w in table:
                    print(f"ok  {name:20} {addr}")
                if mac and not mac_extras(version, table, read):
                    return 1
                if not mac and not page_title(version, win, read):
                    return 1
                osname = "mac" if mac else "windows" if win else "linux"
                if not check_lists(osname, version, read):
                    return 1
                print("native plugins:")
                plugins_ok = check_plugins(osname, version, read)
                break
            print(f"not {version} ({sum(good.values())}/{len(good)} functions fit)")
        for version, table in [] if fits else [OTHER["mac" if mac else "windows" if win else "linux"]]:
            bad = [n for n, addr, length, want in table if fnv1a(read(int(addr, 16), int(length, 16))) != int(want, 16)]
            print(f"only the Settings pages, {version}: {len(table) - len(bad)}/{len(table)} functions fit")
            if not bad:
                check_plugins("mac" if mac else "windows" if win else "linux", version, read)
                print("oncord's Settings pages, the plugins above and those in ON_THEIR_OWN (preload/core/found.c)")
                return 1  # not a build oncord knows as a whole
    if fits is None:
        print("no build oncord knows: native features stay off (Phoenix runs as normal)")
        return 1
    have = {name for name, *_ in table}
    for feature, ways in FEATURES.items():
        print(f"{feature}: {'on' if any(need <= have for need in ways) else 'not ported to this build'}")
    return 0 if plugins_ok else 1


# the page title's site (Linux: ui/page_title.c, Windows: rename_page in native_win.h): {"version", {addr,
# len, fnv}
PAGE_NAMES = re.compile(r'\{"([\d.]+)", \{(0x[0-9a-f]+), (0x[0-9a-f]+), (0x[0-9a-f]+)\}')


def page_title(version, win, read):
    src = (
        (ROOT / "windows" / "native_win.h").read_text(encoding="utf-8")
        if win
        else (ROOT / "preload" / "core" / "builds_linux.h").read_text(encoding="utf-8")
    )
    src = src[src.index("PAGE_NAMES[]") :]
    site = next(
        ([int(x, 16) for x in m.groups()[1:]] for m in PAGE_NAMES.finditer(src) if m.group(1) == version), [0, 0, 0]
    )
    good = bool(site[0]) and fnv1a(read(site[0], site[1])) == site[2]
    print(f"{'ok ' if good else 'BAD'} {'page title site':20} {hex(site[0])}")
    return good


def mac_extras(version, table, read):
    """What native_mac.c checks besides the fingerprints."""
    addr = {name: int(a, 16) for name, a, *_ in table}
    ok = True
    for name, words in MAC_STARTS.items():
        if name in addr:
            good = read(addr[name], 16) == struct.pack("<4I", *words)
            ok &= good
            print(f"{'ok ' if good else 'BAD'} {name:20} starts as the hook expects")
    site = [int(x, 16) for x in MAC_SITES.get(version, "0, 0, 0").split(", ")]
    good = site[0] and fnv1a(read(site[0], site[1])) == site[2]
    ok &= bool(good)
    print(f"{'ok ' if good else 'BAD'} {'page title site':20} {hex(site[0])}")
    return ok


if __name__ == "__main__":
    exe = (
        sys.argv[1]
        if len(sys.argv) > 1
        else sorted(glob.glob(os.path.expanduser("~/.config/discord/phoenix-*/bin/discord-phoenix")))[-1]
    )
    sys.exit(main(exe))
