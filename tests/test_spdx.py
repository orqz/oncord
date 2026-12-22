# SPDX-License-Identifier: GPL-3.0-or-later
"""Every source file starts with its SPDX license line, after a #! line if there is one."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TAG = "SPDX-License-Identifier: GPL-3.0-or-later"
SOURCE_EXT = {".py", ".c", ".h", ".sh", ".java", ".ps1", ".nsi", ".gdb"}
SOURCE_NAMES = {"Makefile", "oncord", "plugins.list"}


def tracked():
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        return [ROOT / n for n in out.splitlines()]
    except (OSError, subprocess.CalledProcessError):  # not a git checkout: walk the tree
        return [p for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.parts and ".venv" not in p.parts]


def wants_tag(p):
    rel = p.relative_to(ROOT).as_posix()
    if rel.startswith("tests/data/"):
        return False
    return p.suffix in SOURCE_EXT or p.name in SOURCE_NAMES


missing = []
checked = 0
for p in tracked():
    if not p.is_file() or not wants_tag(p):
        continue
    checked += 1
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()[:2]
    first = lines[1] if lines and lines[0].startswith("#!") and len(lines) > 1 else (lines[0] if lines else "")
    if TAG not in first:
        missing.append(p.relative_to(ROOT).as_posix())
assert checked > 100, checked
assert not missing, "no SPDX line at the top of: " + ", ".join(missing)
print(f"SPDX lines ok ({checked} source files)")
