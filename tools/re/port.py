# SPDX-License-Identifier: GPL-3.0-or-later

import re
import sys
from pathlib import Path

import capstone

sys.path.insert(0, str(Path(__file__).resolve().parent))
from phx import Image

ROOT = Path(__file__).resolve().parent.parent.parent
MD = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
MD.detail = True


def fnv1a(b):
    h = 0xCBF29CE484222325
    for x in b:
        h = ((h ^ x) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


def pattern(img, start, end):
    code = img.read(start, end - start)
    mask = bytearray(b"\xff" * len(code))
    for ins in MD.disasm(code, start):
        o = ins.address - start
        b = ins.bytes
        rel = None
        if ins.mnemonic in ("call", "jmp") and b[0] in (0xE8, 0xE9):
            rel = (1, 4)
        elif b[0] == 0x0F and 0x80 <= b[1] <= 0x8F:
            rel = (2, 4)
        elif "rip" in ins.op_str:
            d = ins.disp_offset
            rel = (d, 4) if d else None
        if rel:
            for k in range(rel[0], rel[0] + rel[1]):
                mask[o + k] = 0
    return code, bytes(mask)


def search(img, code, mask, limit=4):
    best, run, s = (0, 0), 0, 0
    for i, m in enumerate(mask + b"\0"):
        if m:
            if not run:
                s = i
            run += 1
        else:
            if run > best[1]:
                best = (s, run)
            run = 0
    a0, alen = best
    anchor = code[a0 : a0 + alen]
    v, o, n, _ = img.text
    out, p = [], o
    while len(out) < limit:
        p = img.m.find(anchor, p, o + n)
        if p < 0:
            break
        q = p - a0
        cand = img.m[q : q + len(code)]
        if len(cand) == len(code) and all((c ^ w) & m == 0 for c, w, m in zip(cand, code, mask, strict=False)):
            out.append(v + q - o)
        p += 1
    return out


def main(old_path, new_path):
    src = (ROOT / "preload" / "core" / "builds_linux.h").read_text(encoding="utf-8")
    table = re.findall(r"\[(\w+)\]\s*=\s*\{(0x[0-9a-f]+),\s*(0x[0-9a-f]+),\s*(0x[0-9a-f]+)\}", src)
    old, new = Image(old_path), Image(new_path)
    for name, addr, length, _fnv in table:
        addr, length = int(addr, 16), int(length, 16)
        s = old.func_start(addr)
        e = old.func_end(s)
        whole = s == addr
        code, mask = pattern(old, addr if not whole else s, e)
        hits = search(new, code[:0x400], mask[:0x400])
        if len(hits) != 1:
            print(
                f"{name:20} {addr:#x} -> {'no match' if not hits else 'ambiguous ' + ' '.join(hex(h) for h in hits)}"
                f"  (fn {s:#x}..{e:#x}, {e - s} bytes)"
            )
            continue
        na = hits[0]
        print(f"{name:20} {addr:#x} -> {na:#x}  {length:#x} {fnv1a(new.read(na, length)):#018x}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
