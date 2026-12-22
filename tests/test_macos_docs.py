# SPDX-License-Identifier: GPL-3.0-or-later
"""how-it-works.md says that the macOS copy of Discord is signed again, for as long as macos/oncord does that."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
assert "codesign --force --sign -" in (ROOT / "macos/oncord").read_text(encoding="utf-8")
text = (ROOT / "docs/how-it-works.md").read_text(encoding="utf-8")
assert "hardened runtime" in text and ("signed again" in text or "signs that one itself" in text)
assert "\n## Discord's copy on macOS\n" in text
print("macos docs ok")
