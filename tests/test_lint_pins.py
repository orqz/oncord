# SPDX-License-Identifier: GPL-3.0-or-later
"""CI's lint job runs tools/lint.sh, and installs the tool versions that script pins."""

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
lint = (ROOT / "tools" / "lint.sh").read_text(encoding="utf-8")
ci = (ROOT / ".github" / "workflows" / "checks.yml").read_text(encoding="utf-8")
pins = dict(re.findall(r"^(RUFF|CLANG_FORMAT)_VERSION=(\S+)$", lint, re.M))
assert set(pins) == {"RUFF", "CLANG_FORMAT"}, pins
assert f"ruff=={pins['RUFF']}" in ci and f"clang-format=={pins['CLANG_FORMAT']}" in ci, pins
assert "bash tools/lint.sh" in ci
print("lint pins ok")
