# SPDX-License-Identifier: GPL-3.0-or-later

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import gen_docs

DOC = (ROOT / "docs" / "vencord-plugins.md").read_text(encoding="utf-8")
CHECKLIST = (ROOT / "docs" / "live-checklist.md").read_text(encoding="utf-8")
# oncord's own, or from elsewhere: not in Vencord's list
OWN = {
    "ContextMenuAPI",
    "HideActivities",
    "InAppNotices",
    "KeywordNotify",
    "MessageMenuAPI",
    "NoAvatarDecorations",
    "NoDisplayNameStyles",
    "NoHangStatus",
    "NoNameplates",
    "NoServerTags",
    "NoTypingIndicators",
    "OncordBadges",
    "QuickCSS",
}
WITHOUT_PORT = {"built in", "not needed", "not in oncord"}

plugins = {p["NAME"]: p for p in gen_docs.plugins()}
waiting = set()
for path in (ROOT / "plugins").glob("*/plugin.py"):
    text = path.read_text(encoding="utf-8")
    if re.search(r"^WAITING = True\b", text, re.M):
        waiting.add(re.search(r'^NAME = "(\w+)"', text, re.M)[1])
files = {p.parent.name for p in (ROOT / "plugins").glob("*/plugin.py")}
rows = [
    [c.strip() for c in line[1:-1].split("|")]
    for line in DOC.splitlines()
    if line.startswith("| ") and not line.startswith("| Vencord")
]
problems = []
for row in rows:
    assert len(row) == 4, row
    vencord, oncord, how, here = row
    if oncord == "—":
        if how not in WITHOUT_PORT:
            problems.append(f"{vencord}: no port, but listed as {how!r}")
        if re.sub(r"(?<!^)(?=[A-Z])", "_", vencord).lower() in files:
            problems.append(f"{vencord}: has a port now")
    elif oncord in waiting:
        if how != "waiting":
            problems.append(f"{vencord}: {oncord} is waiting, but listed as {how!r}")
    elif oncord not in plugins:
        problems.append(f"{vencord}: there is no plugin {oncord}")
    elif how != ("native" if plugins[oncord]["PORTED"] else "data"):
        problems.append(f"{vencord}: {oncord} isn't {how}")
    if not here:
        problems.append(f"{vencord}: doesn't say what is different")

names = [r[0] for r in rows]
ported = [r[1] for r in rows if r[1] != "—"]
problems += [f"{n} is listed twice" for n in set(names) if names.count(n) > 1]
problems += [f"{n} isn't in the table (or in OWN here)" for n in (set(plugins) | waiting) - set(ported) - OWN]
problems += [f"{n} has no row in docs/live-checklist.md" for n in plugins if f"\n| {n} |" not in CHECKLIST]
assert not problems, "the docs are out of date:\n  " + "\n  ".join(sorted(problems))
print(f"Vencord's plugins ok ({len(rows)} rows, {len(ported)} ported)")
