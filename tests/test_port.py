# SPDX-License-Identifier: GPL-3.0-or-later
"""tools/re/port.py on two small made-up Windows programs: what moved is found, what's unclear is never written."""

import importlib.util
import random
import struct
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools" / "re"))
if not all(importlib.util.find_spec(m) for m in ("capstone", "numpy")):
    print("skipped: port.py needs capstone and numpy")
    sys.exit(0)

from binary import Binary, fnv1a
from match import EVIDENCE, EXACT, NOT_FOUND, Matcher
from tables import Porter

BASE, TEXT, RDATA, PDATA = 0x140000000, 0x101000, 0x140000, 0x150000


def body(seed, n=12, offset=0x100):
    """Code nothing else has: numbers put in registers, then a struct field read at `offset`."""
    r = random.Random(seed)
    out = [b"\x55\x53\x48\x83\xec\x28"]  # push rbp; push rbx; sub rsp, 0x28
    out += [bytes([0xB8 + r.choice((0, 1, 2, 6, 7))]) + struct.pack("<I", r.getrandbits(32)) for _ in range(n)]
    return [*out, b"\x48\x8b\x81" + struct.pack("<I", offset), b"\x48\x83\xc4\x28\x5b\x5d\xc3"]


def using(seed, *used):
    """The same, with calls (a function's name) and leas (a text's name) in the middle."""
    b = body(seed)
    return [*b[:5], *[("lea" if u.startswith("text") else "call", u) for u in used], *b[5:]]


def build(path, functions, texts):
    """Writes the program and returns {name: address}."""
    at, where, data = TEXT, {}, b""
    for name, parts in functions.items():
        at += -at % 16
        where[name] = at
        at += sum(len(p) if isinstance(p, bytes) else 7 if p[0] == "lea" else 5 for p in parts)
    for name, text in texts.items():
        where[name] = RDATA + len(data)
        data += text.encode() + b"\0"
    code, table = bytearray(b"\xcc" * (at - TEXT)), b""
    for name, parts in functions.items():
        at = where[name]
        for p in parts:
            if not isinstance(p, bytes):
                op = b"\x48\x8d\x0d" if p[0] == "lea" else b"\xe8"  # lea rcx, [rip + x]
                p = op + struct.pack("<i", where[p[1]] - at - len(op) - 4)
            code[at - TEXT : at - TEXT + len(p)] = p
            at += len(p)
        table += struct.pack("<III", where[name], at, RDATA)
    head = bytearray(0x400)
    head[:2] = b"MZ"
    struct.pack_into("<I", head, 0x3C, 0x80)
    struct.pack_into("<4sHH", head, 0x80, b"PE\0\0", 0x8664, 3)
    struct.pack_into("<H", head, 0x80 + 20, 0xF0)
    struct.pack_into("<Q", head, 0x80 + 48, BASE)
    out = bytes(head)
    for k, (name, va, raw, flags) in enumerate(
        (
            (b".text", TEXT, bytes(code), 0x60000020),
            (b".rdata", RDATA, data, 0x40000040),
            (b".pdata", PDATA, table, 0x40000040),
        )
    ):
        raw += b"\0" * (-len(raw) % 8)
        struct.pack_into("<8sIIII", head, 0x80 + 24 + 0xF0 + 40 * k, name, len(raw), va, len(raw), len(out))
        struct.pack_into("<I", head, 0x80 + 24 + 0xF0 + 40 * k + 36, flags)
        out += raw
    path.write_bytes(bytes(head) + out[len(head) :])
    return where


def program(new):
    f = {}
    if new:  # everything after this moves
        f["added"] = body("added", 40)
    f["plain"] = body("plain")
    f["twin_a"] = body("twin", 3)  # the same code twice, told apart by who calls it
    f["user_a"] = using("user_a", "twin_a")
    if new:
        f["added2"] = body("added2", 7)
    f["twin_b"] = body("twin", 3)
    f["user_b"] = using("user_b", "twin_b")
    f["far"] = using("far", "text_two")
    f["four"] = using("four", "text_four")
    f["patched"] = body("patched")
    f["lost"] = body("other" if new else "lost", 20)
    f["offset"] = using("offset", "text_offset")
    if new:  # the struct's field is somewhere else
        f["offset"][-2] = b"\x48\x8b\x81" + struct.pack("<I", 0x118)
    f["copied"] = body("copied")
    f["moved_text"] = using("moved_text", "text_moved")
    if new:
        f["copied_too"] = body("copied")  # nobody calls either
    texts = {"text_new": "a text that is only in the new one"} if new else {}
    return f, {
        **texts,
        "text_offset": "a text that only one function uses",
        "text_moved": "short",
        "text_two": "2.00",
        "text_four": "4.00",
        "end": "." * 40,
    }


HEADER = """// The rows of %(name)s.
enum { FN, NFN };
%(define)sstatic const struct native_build T_BUILDS[] = {
#if NATIVE_WINDOWS
    {"1.0.0", .fn = {
        [FN] = {%(fn)#x, %(size)#x, 0x%(hash)016x},   // the comment stays
     }%(more)s},
#endif
};
"""


def test_port():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        was = build(tmp / "old.exe", *program(False))
        now = build(tmp / "new.exe", *program(True))
        old, new = Binary(tmp / "old.exe"), Binary(tmp / "new.exe")

        def plugin(name, target, size=0x20, more="", define=""):
            d = tmp / "plugins" / name
            d.mkdir(parents=True)
            row = {"name": name, "fn": was[target], "size": size, "hash": fnv1a(old.read(was[target], size))}
            (d / "native.addr.h").write_text(HEADER % {**row, "more": more, "define": define}, encoding="utf-8")
            (d / "native.c").write_text(f'NATIVE_PLUGIN({name}, "{name}", x)\n', encoding="utf-8")

        site = was["patched"] + 6  # its first mov, of 5 bytes
        change = ", ".join(f"0x{x:02x}" for x in old.read(site, 5))
        for name in ("plain", "twin_a", "twin_b", "lost", "offset", "copied"):
            plugin(name, name)
        plugin("patched", "patched", more=f", .patch = {{{{{site:#x}, FROM({change}), TO(0x90)}}}}")
        plugin(
            "text", "moved_text", more=f", .data = {{[FN] = {{{was['text_moved']:#x}, 0x5, 0x{fnv1a(b'short'):016x}}}}}"
        )
        # a patch of only the address in an instruction: it reads another text then
        lea = was["far"] + sum(len(p) for p in body("far")[:5]) + 3
        far = [", ".join(f"0x{x:02x}" for x in struct.pack("<i", was[w] - lea - 4)) for w in ("text_two", "text_four")]
        plugin(
            "far",
            "far",
            more=f", .data = {{[FN] = {{{was['text_four']:#x}, 0x5, 0x{fnv1a(b'4.00' + bytes(1)):016x}}}}}"
            f", .patch = {{{{{lea:#x}, FROM({far[0]}), TO({far[1]})}}}}",
        )
        plugin("shared", "plain", define=f"#define SHARED {was['patched']:#x}\n")
        plugin("listed", "plain", define=f"static const uint64_t LISTED[] = {{\n    {was['patched']:#x},\n}};\n")

        def run(matcher, version, accept=()):
            p = Porter(tmp, matcher, "1.0.0", version)
            p.page = lambda: None  # (only the plugins)
            p.collect()
            p.solve()
            return {t.name: t for t in p.tables}, sorted(p.write(accept))

        def entry(name):
            text = (tmp / "plugins" / name / "native.addr.h").read_text(encoding="utf-8")
            assert text.count('{"2.0.0"') <= 1, f"{name}: written twice"
            return text.partition('{"2.0.0"')[2]

        tables, done = run(Matcher(old, new), "2.0.0")
        kind = {n: t.items[0].place.kind for n, t in tables.items()}
        assert done == ["far", "patched", "plain", "text", "twin_a", "twin_b"], done
        assert kind["plain"] == kind["patched"] == EXACT
        assert kind["twin_a"] == kind["twin_b"] == EVIDENCE, "told apart by their callers"
        assert kind["copied"] == kind["lost"] == NOT_FOUND
        assert {a for a, _ in tables["copied"].items[0].place.near} == {now["copied"], now["copied_too"]}
        assert tables["shared"].state == "missing", "an address every build shares keeps the plugin out"
        assert tables["offset"].state == "check" and "0x100 -> 0x118" in tables["offset"].doubts[0]
        for name, target in (
            ("plain",) * 2,
            ("twin_a",) * 2,
            ("twin_b",) * 2,
            ("patched",) * 2,
            ("text", "moved_text"),
        ):
            row = f"{{{now[target]:#x}, 0x20, 0x{fnv1a(new.read(now[target], 0x20)):016x}}},   // the comment stays"
            assert row in entry(name), (name, entry(name))
        assert f"{{{now['patched'] + 6:#x}, FROM({change}), TO(0x90)}}" in entry("patched")
        assert f"{{{now['text_moved']:#x}, 0x5," in entry("text")
        lea = now["far"] + lea - was["far"]
        far = [", ".join(f"0x{x:02x}" for x in struct.pack("<i", now[w] - lea - 4)) for w in ("text_two", "text_four")]
        assert f"{{{lea:#x}, FROM({far[0]}), TO({far[1]})}}" in entry("far"), entry("far")
        assert not any(entry(n) for n in ("copied", "lost", "offset", "shared", "listed"))

        tables, done = run(Matcher(old, new), "2.0.0", ["offset", "lost", "copied"])
        assert done == ["offset"], "what's missing isn't written even when named, and nothing is written twice"
        assert f"{{{now['offset']:#x}, 0x20," in entry("offset")

        m = Matcher(old, new)
        m.by_hand(was["copied"], now["copied"])
        assert run(m, "2.0.0")[1] == ["copied"], "one that a person found"

        tables, _ = run(Matcher(old, old), None)
        for name, t in tables.items():
            assert name in ("shared", "listed") or all(i.place.addr == i.old for i in t.items), (
                f"{name}: the same program twice"
            )


if __name__ == "__main__":
    test_port()
    print("port.py: moved, twin and patched code found; copied, lost and changed code not written")
