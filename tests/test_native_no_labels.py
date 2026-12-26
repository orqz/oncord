#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Native code never looks for a text that Discord translates ("Copy ID", "us-Connected Apps"): it would work in
English only."""

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILES = [
    f
    for d in ("preload", "windows", "macos", "plugins")
    for f in sorted((ROOT / d).rglob("*.[ch]"))
    if not f.name.endswith("prints.h") and "prints_" not in f.name and "test" not in f.name
]
COMPARES = re.compile(
    r"\b(?:memcmp|memmem|str(?:n|case|ncase)?cmp|strstr|lstrcmpi?[AW]|\w*_(?:has|is|eq|starts|ends)|\w*find_row\w*)\s*\("
)
TEXT = re.compile(r'"((?:[^"\\]|\\.)*)"')

# Texts that aren't Discord's, or that it never translates
KNOWN = {
    "us-logout": "a fixed id in Phoenix, not made from the label",
    r"\x09us-oncord": "made from the title we write ourselves (page_title.c)",
    r"\x06oncord": "the same title",
    "PhoenixPHOENIX": "bytes of the program, not of a text on screen",
    "(edited)": "MessageLogger writes it itself",
    "currentServer": "a setting's value, from NoServerEmojis' plugin.py",
    "False": "written by plugin.py",
    "friendNicknames": "a setting's name, from ShowMeYourName's plugin.py",
    "channel ": "a command, from core/profile_lines.py",
    "oncord ": "oncord's own version line",
    "Your plugins": "a type on oncord's own page, from own_plugins.py",
    "OVF1": "the first bytes of VoiceMessages' own file",
    "Discord.exe": "a file",
    ".app/Contents/MacOS/Discord": "a file",
    r"PE\0\0\x64\x86": "a file's first bytes",
    r"\177ELF\2\1": "a file's first bytes",
    "__TEXT": "a segment",
    "__LINKEDIT": "a segment",
    "-----BEGIN CERTIFICATE-----": "a file",
    "-----END CERTIFICATE-----": "a file",
}
OK = re.compile(r"[a-z0-9_.~!<@\t:/%*=-]*")  # an id, a file's or a setting's name


def call(text, start):
    depth = 0
    for m in re.compile(r'"(?:[^"\\]|\\.)*"|[()]').finditer(text, start):
        depth += {"(": 1, ")": -1}.get(m[0], 0)
        if not depth:
            return text[start : m.end()]
    return text[start:]


def compared(src):
    """Written there, or a #define or a constant of the same file."""
    src = re.sub(r"^[ \t]*//.*$|(?<=[;{}])[ \t]*//.*$", "", src, flags=re.M)
    named = dict(re.findall(r'^#define (\w+) "((?:[^"\\]|\\.)*)"', src, re.M))
    named.update(re.findall(r'\b(\w+)\[\] = "((?:[^"\\]|\\.)*)"', src))
    for m in COMPARES.finditer(src):
        args = call(src, m.end() - 1)
        yield from TEXT.findall(args)
        yield from (named[w] for w in re.findall(r"\b\w+\b", TEXT.sub("", args)) if w in named)


def labels(src):
    for t in compared(src):
        plain = t.replace(r"\0", "").replace(r"\t", "\t").replace(r"\n", "")
        if t not in KNOWN and (not OK.fullmatch(plain) or plain.startswith("us-")):
            yield t


def test_it_finds_them():
    bad = 'if (entry_id_is(e, "us-Connected Apps") || !strcmp(s, "Mark As Read")) x();'
    assert list(labels(bad)) == ["us-Connected Apps", "Mark As Read"]
    assert list(labels('#define WANT "Copy ID"\nif (!memcmp(p, WANT, n)) x();')) == ["Copy ID"]
    assert list(labels('static const char w[] = "Répondre";\nreturn me_has(v, w);')) == ["Répondre"]
    assert not list(labels('if (me_has(v, "guild-settings") && !strcmp(k, "tab")) text(out, "Copy ID");'))


def test_native_code():
    assert len(FILES) > 150, len(FILES)
    bad = [f"{f.relative_to(ROOT)}: {t!r}" for f in FILES for t in labels(f.read_text(encoding="utf-8"))]
    assert not bad, "a text on screen changes with Discord's language, find it another way:\n" + "\n".join(bad)


if __name__ == "__main__":
    test_it_finds_them()
    test_native_code()
    print("no labels ok")
