# SPDX-License-Identifier: GPL-3.0-or-later
"""Prints every module the plugins import, one per line, for windows/build.ps1: PyInstaller doesn't see
them, as the proxy loads plugins by path."""

import ast
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))


def is_module(name):
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):  # its parent is a plain module
        return False


def imports(source):
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            yield from (name.name for name in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            yield node.module
            if not (ROOT / "core" / f"{node.module}.py").exists():  # looking inside one would run it
                yield from (f"{node.module}.{name.name}" for name in node.names)


if __name__ == "__main__":
    found = set()
    for plugin in (ROOT / "plugins").glob("*/plugin.py"):
        found.update(imports(plugin.read_text(encoding="utf-8")))
    print("\n".join(sorted(name for name in found if is_module(name))))
