# SPDX-License-Identifier: GPL-3.0-or-later

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
assert "codesign --force --sign -" in (ROOT / "macos/oncord").read_text(encoding="utf-8")
for name in ("README.md", "docs/how-it-works.md"):
    text = (ROOT / name).read_text(encoding="utf-8")
    assert "hardened runtime" in text and ("signed again" in text or "signs that one itself" in text), name
assert "\n## Discord's copy on macOS\n" in (ROOT / "docs/how-it-works.md").read_text(encoding="utf-8")
assert "how-it-works.md#discords-copy-on-macos" in (ROOT / "README.md").read_text(encoding="utf-8")
print("macos docs ok")
