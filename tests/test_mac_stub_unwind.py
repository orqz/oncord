# SPDX-License-Identifier: GPL-3.0-or-later
"""The native build's top-level asm blocks assemble for each Mac target and for Linux x86-64, so one under
the wrong #if fails here.

Also: macOS arm64 stubs that make a stack frame (stp x29, x30) must have a frame description (FDE). Phoenix unwinds on
panic; without CFI the unwinder stops at the stub and the app aborts.

Needs clang and llvm-dwarfdump; skipped without them.
"""

import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILES = [
    "plugins/full_search_context/native.c",
    "plugins/message_menu_api/native.c",
    "plugins/force_owner_crown/native.c",
    "plugins/fake_nitro/native.c",
    "plugins/open_in_app/native.c",
    "plugins/anonymise_file_names/native.c",
    "plugins/jump_to_top/native.c",
    "plugins/better_role_dot/native.c",
    "plugins/role_color_everywhere/native.c",
    "preload/native/chat_bar.h",
    "preload/native/chat_pane.h",
    "preload/native/member_list.h",
    "preload/native/menu_entries.h",
    "preload/native/mouse.h",
    "preload/native/profile.h",
    "preload/native/rail.h",
    "plugins/mention_avatars/native.c",
    "plugins/message_logger/native.c",
    "plugins/pin_dms/native.c",
    "plugins/fav_emoji_first/native.c",
    "macos/native_mac.c",
]
if not shutil.which("clang") or not shutil.which("llvm-dwarfdump"):
    print("mac stub unwind: no clang / llvm-dwarfdump, skipped")
    sys.exit(0)


def asm_blocks(text):
    """The string literals inside each __asm__( ... ); of preprocessed C, joined."""
    out = []
    for m in re.finditer(r"__asm__\s*\(", text):
        i, depth, j = m.end(), 1, m.end()
        while depth:
            c = text[j]
            if c == '"':
                j += 1
                while text[j] != '"':
                    j += 2 if text[j] == "\\" else 1
            elif c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
            j += 1
        lits = re.findall(r'"((?:\\.|[^"\\])*)"', text[i : j - 1])
        out.append(bytes("".join(lits), "utf-8").decode("unicode_escape"))
    return out


def unit_asm(target, d):
    """The top-level asm of oncord_native.c for target, joined."""
    fake = pathlib.Path(d) / ("sys-" + target)
    fake.mkdir()
    for _ in range(100):
        pre = subprocess.run(
            [
                "clang",
                "-E",
                "-P",
                "-w",
                f"--target={target}",
                "-isystem",
                str(fake),
                str(ROOT / "preload" / "oncord_native.c"),
            ],
            capture_output=True,
            text=True,
        )
        m = re.search(r"'([^']+)' file not found", pre.stderr)
        if not m:
            break
        (fake / m.group(1)).parent.mkdir(parents=True, exist_ok=True)
        (fake / m.group(1)).touch()
    # file-scope asm statements only, not the asm("name") labels on declarations
    top = re.sub(r"\)\s*__asm__\s*\(", ") __label__(", top_level(pre.stdout))
    return "\n".join(asm_blocks(top))


def top_level(text):
    """text with everything inside { } blanked, so only file-scope asm is left."""
    out, depth, j = [], 0, 0
    while j < len(text):
        c = text[j]
        if c in "\"'":
            k = j + 1
            while text[k] != c:
                k += 2 if text[k] == "\\" else 1
            if depth == 0:
                out.append(text[j : k + 1])
            j = k + 1
            continue
        depth += (c == "{") - (c == "}")
        if depth == 0:
            out.append(";" if c == "}" else c)  # a body ends a declaration
        j += 1
    return "".join(out)


per_target = {}
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    for target in ("x86_64-apple-macos13", "arm64-apple-macos13", "arm64e-apple-macos13", "x86_64-linux-gnu"):
        a = unit_asm(target, d)
        s = pathlib.Path(d) / f"{target}.s"
        s.write_text(a + "\n")
        r = subprocess.run(
            ["clang", f"--target={target}", "-c", str(s), "-o", str(s.with_suffix(".o"))],
            capture_output=True,
            text=True,
        )
        assert r.returncode == 0, (target, r.stderr[:3000])
        per_target[target] = len(re.findall(r"^\s*\w+:", a, re.M))
        if "apple" in target and "arm64" in target:
            assert a.count(".cfi_startproc") == a.count("stp x29, x30, [sp, #-"), target
        if target.startswith("arm64e"):
            # arm64e signs our function pointers but not Phoenix's code: a stub that reaches a trampoline with
            # a plain br/blr needs the pointer stored without its signature (RAW), else braaz/blraaz
            c_src = "\n".join(
                f.read_text(encoding="utf-8") for d in ("preload", "plugins") for f in (ROOT / d).rglob("*.[ch]")
            )
            c_src += "\n".join(f.read_text(encoding="utf-8") for f in (ROOT / "macos").glob("*.[ch]"))
            for m in re.finditer(
                r"adrp x16, _(\w+)@PAGE\n(?:(?!adrp|\bbr|\bblr|braaz|blraaz).)*?\b(bl?r) x16\b", a, re.S
            ):
                assert re.search(m.group(1) + r"(\[\w+\])? = (\(\w+\))?RAW\(", c_src), (
                    f"{m.group(1)} is reached with a plain {m.group(2)} on arm64e: store it with RAW()"
                )


framed = 0
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    for f in FILES:
        src = ROOT / f
        # the Mac side of each file, as the Mac build sees it (plus the stubs its macros make)
        extra = ""
        if f.endswith("menu_entries.h"):
            extra = "ME_AROUND_STUB(oncord_test_around, oncord_b, oncord_a, oncord_o);\n"
        code = f'#include "{src}"\n{extra}'
        pre = subprocess.run(
            [
                "clang",
                "-E",
                "-P",
                "-w",
                "-DNATIVE_MAC=1",
                "-DNATIVE_LINUX=0",
                "-DNATIVE_WINDOWS=0",
                "-D__APPLE__=1",
                "-I",
                str(ROOT / "preload"),
                "-I",
                str(ROOT / "preload" / "native"),
                "-x",
                "c",
                "-",
            ],
            input=code,
            capture_output=True,
            text=True,
        )
        text = pre.stdout
        for k, a in enumerate(asm_blocks(text)):
            if "stp x29, x30, [sp, #-" not in a:
                continue
            s = pathlib.Path(d) / f"{src.stem}{k}.s"
            s.write_text(a + "\n")
            o = s.with_suffix(".o")
            subprocess.run(["clang", "-target", "arm64-apple-macos11", "-c", str(s), "-o", str(o)], check=True)
            dump = subprocess.run(["llvm-dwarfdump", "--eh-frame", str(o)], capture_output=True, text=True).stdout
            dump += subprocess.run(["llvm-objdump", "--unwind-info", str(o)], capture_output=True, text=True).stdout
            stubs = re.findall(r"^_(\w+):\s*$", a, re.M)
            starts = a.count("stp x29, x30, [sp, #-")
            procs = a.count(".cfi_startproc")
            assert procs == starts and a.count(".cfi_endproc") == starts, (f, k, stubs, procs, starts)
            entries = len(re.findall(r"\bFDE\b", dump)) + len(re.findall(r"start:\s+0x", dump))
            assert entries >= starts, (f, k, stubs, dump[:2000])
            framed += starts

if framed == 0:
    print("mac stub unwind: couldn't preprocess the Mac stubs here, skipped")
    sys.exit(0)
assert framed >= 9, framed
print(f"mac stub unwind ok ({framed} framed stubs; asm labels assembled per target: {per_target})")
