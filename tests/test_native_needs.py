# SPDX-License-Identifier: GPL-3.0-or-later
"""What a plugin's native part needs from oncord's own table is there on every system the plugin runs on. Without an
address the part stays off, and only dll.log says so."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLES = {
    "linux": ROOT / "preload/core/builds_linux.h",
    "windows": ROOT / "windows/native_builds.h",
    "macos": ROOT / "macos/native_builds.h",
}
NEED = re.compile(r"static const int need\[\] = \{(.*?)\};", re.S)
NAME = re.compile(r"\b[A-Z][A-Z0-9_]+\b")


def names(text):
    text = re.sub(r"//[^\n]*", "", text)
    return {n for body in NEED.findall(text) for n in NAME.findall(body)}


def systems(plugin):
    m = re.search(r"^SYSTEMS = \((.*?)\)", (plugin / "plugin.py").read_text(encoding="utf-8"), re.M)
    return re.findall(r'"(\w+)"', m.group(1)) if m else list(TABLES)


slots = set(NAME.findall(re.sub(r"//[^\n]*", "", (ROOT / "preload/core/build.h").read_text(encoding="utf-8"))))
have = {s: set(re.findall(r"\[(\w+)\]\s*=\s*\{0x", p.read_text(encoding="utf-8"))) for s, p in TABLES.items()}
missing, seen = [], 0
for src in sorted([*ROOT.glob("plugins/*/*.c"), *ROOT.glob("preload/native/*.h")]):
    where = systems(src.parent) if (src.parent / "plugin.py").exists() else list(TABLES)
    for name in sorted(names(src.read_text(encoding="utf-8")) & slots):
        seen += 1
        missing += [f"{src.relative_to(ROOT)}: {name} has no address on {s}" for s in where if name not in have[s]]
assert seen > 40, seen
assert not missing, "\n".join(missing)
print(f"native needs ok ({seen} looked up)")
