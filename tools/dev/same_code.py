# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare the native library's disassembly function by function, for moves and renames.

    tools/dev/same_code.sh [--no-numbers] [--rename=old:new ...] [BASE] [linux|windows|all]

Compares the native C of BASE (a git revision, default HEAD) with the working tree. Addresses are left out, and
literals are compared by their bytes, so code that only moved is the same. Exits 1 if anything differs.

--no-numbers      ignore every number, for a change that only moves struct fields or table entries
--rename=old:new  compare function old in BASE with new in the working tree
"""

import difflib
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FLAGS = ["-O2", "-Wall", "-Wextra", "-ffunction-sections", "-fdata-sections", "-fno-inline-functions-called-once"]
WIN = [
    "clang",
    "--target=x86_64-w64-windows-gnu",
    "-nostdlib",
    "-fno-stack-protector",
    "-fno-builtin",
    "-isystem",
    "/usr/include/wine/windows",
    "-isystem",
    "/usr/include/wine/msvcrt",
]


def objects(tree, out, which):
    """Compile tree's native sources into out: [(label, object)]."""
    jobs = []
    if which in ("linux", "all"):
        for src in ("preload/oncord_native.c", "preload/oncord_ui.c", "preload/oncord_preload.c"):
            if (tree / src).exists():
                jobs.append(("linux:" + Path(src).stem, ["cc", "-fPIC"] + FLAGS, tree / src))
    if which in ("windows", "all"):
        for src in ("preload/oncord_native.c", "windows/oncord_win.c"):
            if (tree / src).exists():
                jobs.append(("windows:" + Path(src).stem, WIN + FLAGS, tree / src))
    done = []
    for label, cc, src in jobs:
        obj = out / (label.replace(":", "-") + ".o")
        r = subprocess.run(cc + ["-w", "-c", str(src), "-o", str(obj)], cwd=src.parent, capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"{label}: build failed in {tree}\n{r.stderr}")
        done.append((label, obj))
    return done


def section_bytes(obj):
    """Every section's bytes, by name and by number ("#12": COFF objects have many sections of one name)."""
    order = []
    for line in subprocess.run(["objdump", "-h", str(obj)], capture_output=True, text=True).stdout.splitlines():
        m = re.match(r"^\s*(\d+) (\S+)\s", line)
        if m:
            order.append([int(m.group(1)), m.group(2), False])
        elif order and "CONTENTS" in line:
            order[-1][2] = True
    with_contents = [o for o in order if o[2]]
    out, cur, k = {}, None, 0
    for line in subprocess.run(["objdump", "-s", str(obj)], capture_output=True, text=True).stdout.splitlines():
        m = re.match(r"Contents of section (\S+):", line)
        if m:
            cur = bytearray()
            out[m.group(1)] = cur
            if k < len(with_contents) and with_contents[k][1] == m.group(1):
                out[f"#{with_contents[k][0]}"] = cur
            k += 1
            continue
        m = re.match(r" ([0-9a-f]+) ((?:[0-9a-f]{2,8} ){1,4})", line)
        if m and cur is not None:
            cur += bytes.fromhex(m.group(2).replace(" ", ""))
    return out


def symbols(obj):
    """{label: (section, offset, is a string)} of literals. ELF: GCC's local .LC12; COFF: clang's .str.12."""
    out = {}
    for line in subprocess.run(["objdump", "-t", str(obj)], capture_output=True, text=True).stdout.splitlines():
        m = re.match(r"^([0-9a-f]+) l\s+(\S+)\s+[0-9a-f]+ (\.L\S+)$", line)
        if m and re.search(r"\.str|\.cst", m.group(2)):
            out[m.group(3)] = (m.group(2), int(m.group(1), 16), ".str" in m.group(2))
        m = re.match(r"^\[\s*\d+\]\(sec\s+(\d+)\).*\(scl\s+3\).*0x([0-9a-f]+) (\.str\S*|__real@\S+|\.LCPI\S+)$", line)
        if m:
            out[m.group(3)] = (f"#{int(m.group(1)) - 1}", int(m.group(2), 16), m.group(3).startswith(".str"))
    return out


def literal(secs, sec, off, string):
    """What a reference into a literal section points at: its text or bytes."""
    data = secs.get(sec)
    if data is None or not 0 <= off < len(data):
        return None
    if string:
        end = data.find(b"\0", off)
        return repr(bytes(data[off : end if end >= 0 else len(data)]))
    m = re.search(r"cst(\d+)", sec)
    n = int(m.group(1)) if m else len(data)
    return bytes(data[off - off % n : off - off % n + n]).hex()


def normalise_symbol(s):
    # static locals and clones get numbers in the order the compiler meets them
    return re.sub(r"\.(\d+)(?=\b|$)", "", s)


def reference(secs, syms, kind, sym, add):
    """A relocation, as what it refers to rather than where that is."""
    if sym in syms:  # a string or constant: show its contents
        sec, value, string = syms[sym]
        off = value + add + (4 if kind.startswith("R_X86_64_PC32") else 0)
        lit = literal(secs, sec, off, string)
        if lit is not None:
            return f"{kind} <{lit}>"
    elif re.search(r"\.str|\.cst", sym) and not sym.startswith(".str"):  # ELF: a literal section itself
        lit = literal(secs, sym, add + (4 if kind.startswith("R_X86_64_PC32") else 0), ".str" in sym)
        if lit is not None:
            return f"{kind} <{lit}>"
    return f"{kind} {normalise_symbol(sym)}{add:+#x}"


def functions(obj, numbers=True):
    """{function: [normalised lines]} of an object built with -ffunction-sections."""
    secs = section_bytes(obj)
    syms = symbols(obj)
    text = subprocess.run(
        ["objdump", "-dr", "-w", "--no-show-raw-insn", "--no-addresses", str(obj)], capture_output=True, text=True
    ).stdout
    funcs, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^<(.+)>:$", line)
        if m:
            cur = normalise_symbol(m.group(1))
            funcs[cur] = []
            continue
        if cur is None or not line.strip() or line.startswith("Disassembly of section"):
            continue
        reloc = ""
        m = re.search(r"\t((?:R|IMAGE_REL)_[A-Z0-9_]+)\t(\S+?)([+-]0x[0-9a-f]+)?$", line)
        if m:
            reloc = " " + reference(secs, syms, m.group(1), m.group(2), int(m.group(3) or "0", 16))
            line = line[: m.start()]
        line = re.sub(r"\s+#.*$", "", line.strip())  # objdump's comments
        line = re.sub(r"\b[0-9a-f]+ <([^>]+)>", lambda m: "<" + normalise_symbol(m.group(1)) + ">", line)
        if reloc:  # the target objdump shows before relocation means nothing
            line = re.sub(r"<[^>]*>", "<>", line)
        if not numbers:  # --no-numbers: offsets and constants left out too
            line = re.sub(r"\$?-?0x[0-9a-f]+|\$-?\d+\b", "N", line)
            reloc = re.sub(r"[+-]0x[0-9a-f]+$", "", reloc)
        funcs[cur].append(re.sub(r"\s+", " ", line) + reloc)
    return funcs


def main():
    args = sys.argv[1:]
    numbers = "--no-numbers" not in args
    args = [a for a in args if a != "--no-numbers"]
    renames = {}  # --rename=old:new (a function that only changed its name)
    for a in [a for a in args if a.startswith("--rename=")]:
        old, new = a[len("--rename=") :].split(":")
        renames[old] = new
    args = [a for a in args if not a.startswith("--rename=")]
    which = args.pop() if args and args[-1] in ("linux", "windows", "all") else "linux"
    base = args[0] if args else "HEAD"
    with tempfile.TemporaryDirectory(prefix="same_code.") as tmp:
        tmp = Path(tmp)
        a_tree = tmp / "a"
        a_tree.mkdir()
        archive = subprocess.run(["git", "-C", str(ROOT), "archive", base], capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(a_tree)], input=archive, check=True)
        (tmp / "oa").mkdir()
        (tmp / "ob").mkdir()
        a = dict(objects(a_tree, tmp / "oa", which))
        b = dict(objects(ROOT, tmp / "ob", which))
        differ = 0
        for label in sorted(set(a) | set(b)):
            fa = functions(a[label], numbers) if label in a else {}
            for old, new in renames.items():  # its name, also in jumps within itself
                if old in fa:
                    fa[new] = [line.replace("<" + old + "+", "<" + new + "+") for line in fa.pop(old)]
            fb = functions(b[label], numbers) if label in b else {}
            gone, new = sorted(set(fa) - set(fb)), sorted(set(fb) - set(fa))
            changed = [f for f in sorted(set(fa) & set(fb)) if fa[f] != fb[f]]
            same = len(set(fa) & set(fb)) - len(changed)
            print(f"{label}: {same} functions the same, {len(changed)} differ, {len(gone)} gone, {len(new)} new")
            for f in gone:
                print(f"  - {f}")
            for f in new:
                print(f"  + {f}")
            for f in changed:
                print(f"  ~ {f}")
                diff = list(difflib.unified_diff(fa[f], fb[f], lineterm="", n=1))[2:]
                for line in diff[:12]:
                    print("      " + line)
                if len(diff) > 12:
                    print(f"      ... {len(diff) - 12} more lines")
            differ |= bool(gone or new or changed)
        print("same code" if not differ else "code differs")
        sys.exit(1 if differ else 0)


if __name__ == "__main__":
    main()
