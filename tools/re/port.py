# SPDX-License-Identifier: GPL-3.0-or-later
"""Move oncord's address tables to a new Phoenix build.

    python -I tools/re/port.py OLD NEW                      # report only
    python -I tools/re/port.py OLD NEW --write              # and add the entries that are sure
    python -I tools/re/port.py OLD NEW --write --checked PinDMs,Oneko   # also these, after a look
    python -I tools/re/port.py OLD NEW --write --found 0x1234=0x1300    # functions you found yourself: OLD=NEW,...

OLD is the Phoenix program of a build the tables know, NEW the new one, both for the same OS: discord-phoenix (Linux),
Discord.exe (Windows) or Discord (macOS, arm64). It goes through oncord's own table and every native plugin's.

Each address is "exact" (the same code, once in both), found by "evidence" (match.py says which kinds) or not found.
A table is written only when everything in it was found. One where the code changed in a way that can matter (struct
offsets, code checked in full) waits for a person and --checked. A plugin with no entry stays off.

--version X   the new build's version, if it can't be read from NEW or its path
--root DIR    another copy of the repo
--all         list every address

Run it again after doing some by hand: it leaves alone what already has an entry for the new build.
Then: python -I -X utf8 tests/check_native.py NEW. Needs capstone and numpy.
"""

import argparse
import re
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from binary import Binary, fnv1a
from match import EVIDENCE, EXACT, NOT_FOUND, Matcher
from tables import OTHER_FILE, PAGE_FILE, ROW, Porter, blank, other_part


def known_version(root, img):
    """Which of the versions in oncord's own table img is, or None."""
    plain, other = (blank((Path(root) / f).read_text(encoding="utf-8")) for f in (PAGE_FILE[img.os], OTHER_FILE))
    start, end = other_part(other, img.os)
    for part in (plain[plain.index(" BUILDS[]") :], other[start:end]):
        for m in re.finditer(r'\{"([\d.]+)",(.*?)\n    \}', part, re.S):
            rows = [[int(x, 16) for x in r.group(2, 4, 6)] for r in ROW.finditer(m.group(2))]
            if rows and all(fnv1a(img.read(a, n)) == h for a, n, h in rows):
                return m.group(1)
    return None


def version_of(img):
    """The build's version, from the file (Windows) or its path."""
    if img.os == "windows":
        m = re.search("ProductVersion".encode("utf-16le") + rb"\0{2,6}((?:[\d.]\0)+)", img.m)
        if m:
            return m.group(1).decode("utf-16le")
    m = re.search(r"phoenix-(\d+(?:\.\d+)+)", img.path)
    return m and m.group(1)


def near(place):
    return ", ".join(f"{a:#x}{f' ({why})' if why else ''}" for a, why in place.near[:4])


HINTS = {
    "sidebar": "tools/re: line up the old and new code of SIDEBAR_RENDER",
    "patch": "disassemble the function in both builds and find the same instructions",
    "START": "write the START by hand, or hook another way (hook_call)",
    "shared": "give the array one value for each build where it's used",
    "data": "find the code that used it (phx.py / macho.py refs) in the new build",
    "code": "the comment in the header says how it was found the first time",
}


def hint(porter, item):
    if item.name.endswith("_START"):
        return HINTS["shared"]
    if item.name.startswith("START"):
        return HINTS["START"]
    if item.name.startswith("patch"):
        return HINTS["patch"]
    return HINTS["code" if porter.old.is_code(item.old) else "data"]


def report(porter, every=False, out=print):
    ready = [t for t in porter.tables if t.state == "ready"]
    check = [t for t in porter.tables if t.state == "check"]
    missing = [t for t in porter.tables if t.state == "missing"]
    kinds = Counter()
    for _old, place in {(i.old, i.place) for t in porter.tables for p in t.parts for i in p.items}:
        kinds[place.kind] += 1
    out(f"{kinds[EXACT]} addresses exact, {kinds[EVIDENCE]} by other evidence, {kinds[NOT_FOUND]} not found")

    def count(t):
        c = Counter(i.place.kind for p in t.parts for i in p.items)
        return ", ".join(f"{c[k]} {word}" for k, word in ((EXACT, "exact"), (EVIDENCE, "by evidence")) if c[k])

    out(f"\nDONE ({len(ready)} of {len(porter.tables)} tables)")
    for t in ready:
        out(f"  {t.name}: {count(t)}")
        for i in [i for p in t.parts for i in p.items]:
            if every or i.place.changed:
                out(f"      {i.name} {i.old:#x} -> {i.place.addr:#x}  {i.place.kind}: {i.place.why}")
    if check:
        out(f"\nLOOK AT THESE, then --checked NAME ({len(check)}): all found, but the code changed where it can matter")
        for t in check:
            out(f"  {t.name}: {count(t)}")
            for d in dict.fromkeys(d for p in t.parts for d in p.doubts):
                out(f"      {d}")
    if missing:
        out(f"\nBY HAND ({len(missing)}): not written, the plugin stays off")
        said = set()
        for t in missing:
            out(f"  {t.name}: {count(t) or 'nothing found'}, {len(t.missing)} missing")
            for i in t.missing:
                again = (i.old, i.name) in said
                said.add((i.old, i.name))
                out(f"      {i.name} {i.old:#x}: " + ("as above" if again else i.place.why))
                if not again:
                    if i.place.near:
                        out(f"          nearest: {near(i.place)}")
                    out(f"          hint: {hint(porter, i)}")
            for d in dict.fromkeys(d for p in t.parts for d in p.doubts):
                out(f"      check too: {d}")
    if porter.tables and porter.tables[0].name == "oncord" and porter.tables[0].state != "ready":
        out("\noncord's own table isn't done. Until it is, no native plugin runs on the new build.")


def port(old, new, root, version=None, write=False, checked=(), every=False, out=print, found=()):
    old, new = Binary(old), Binary(new)
    if old.os != new.os:
        raise SystemExit(f"OLD is for {old.os} and NEW for {new.os}")
    known = known_version(root, old)
    if not known:
        raise SystemExit("OLD is no build that oncord's table knows")
    version = version or version_of(new)
    out(f"{old.os}: {known} -> {version or 'a build of unknown version (--version)'}")
    if write and not version:
        raise SystemExit("say which build NEW is: --version X")
    if write and not re.fullmatch(r"\d+(\.\d+)+", version):
        raise SystemExit(f"{version!r} isn't a version")
    if write and version == known:
        raise SystemExit(f"NEW is {known} too: there's nothing to write")
    porter = Porter(root, Matcher(old, new), known, version)
    porter.collect()
    for a, b in found:
        porter.m.by_hand(a, b)
    porter.solve()
    names = {t.name for t in porter.tables}
    if set(checked) - names:
        raise SystemExit(f"no such table: {', '.join(sorted(set(checked) - names))}")
    report(porter, every, out)
    if write:
        done = porter.write(checked)
        out(f"\nWrote {len(done)} entries for {version}: {', '.join(done) or 'none'}")
    return porter


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("old")
    p.add_argument("new")
    p.add_argument("--write", action="store_true")
    p.add_argument("--checked", default="", metavar="NAME,NAME")
    p.add_argument("--found", default="", metavar="OLD=NEW,OLD=NEW")
    p.add_argument("--version")
    p.add_argument("--root", default=HERE.parent.parent, type=Path)
    p.add_argument("--all", action="store_true")
    a = p.parse_args()
    began = time.monotonic()
    found = [tuple(int(x, 16) for x in pair.split("=")) for pair in a.found.split(",") if pair]
    port(a.old, a.new, a.root, a.version, a.write, [n for n in a.checked.split(",") if n], a.all, found=found)
    print(f"\n{time.monotonic() - began:.0f} seconds")


if __name__ == "__main__":
    main()
