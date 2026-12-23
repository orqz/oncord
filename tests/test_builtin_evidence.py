# SPDX-License-Identifier: GPL-3.0-or-later
"""Vencord plugins recorded as built into Phoenix ("built in" rows in docs/vencord-plugins.md): the texts
below must be in the Phoenix binary the native tables are for. That part is skipped without a Linux Phoenix
(path as an argument)."""

import glob
import mmap
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = "2.0.101989"

# plugin -> (why it is built in, [texts that show it])
EVIDENCE = {
    "shikiCodeblocks": (
        "highlighting with themed token colours, a long language list and a copy button",
        [
            b"discord_common/rust/syntax_highlighting/src/lexer.rs",  # Phoenix's own highlighter
            b"crates/highlight/src/lib.rs",
            b"code-keyword",
            b"code-string",
            b"code-comment",  # token colours, one per kind
            b"code-copy-copied",  # the copy button's "copied" state
            b"kotlin",
            b"haskell",
            b"elixir",
            b"terraform",
            b"svelte",
            b"zephir",  # language names it knows
        ],
    ),
}


def binary():
    if len(sys.argv) > 1:
        return sys.argv[1]
    if os.environ.get("PHX"):
        return os.environ["PHX"]
    found = sorted(glob.glob(os.path.expanduser(f"~/.config/discord/phoenix-{BUILD}/bin/discord-phoenix")))
    return found[-1] if found else None


docs = (ROOT / "docs" / "vencord-plugins.md").read_text(encoding="utf-8")
for name in EVIDENCE:
    row = re.search(r"^\| " + name + r" \| — \|([^|]*)\|", docs, re.M)
    assert row and "built in" in row.group(1), f"{name}: docs/vencord-plugins.md should say built in"

path = binary()
if not path or not os.path.exists(path):
    print("(no Linux Phoenix found: evidence not checked)")
    sys.exit(0)
with open(path, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
    for name, (why, texts) in EVIDENCE.items():
        missing = [t.decode() for t in texts if m.find(t) < 0]
        assert not missing, f"{name} ({why}): not in {path}: {missing}"
print("built-in evidence ok")
