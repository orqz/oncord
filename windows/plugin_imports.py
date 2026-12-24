# SPDX-License-Identifier: GPL-3.0-or-later
"""Prints every module the plugins import, and Python's own ones for the plugins people write themselves, one per
line, for windows/build.ps1: PyInstaller doesn't see them, as the proxy loads plugins by path."""

import ast
import importlib.util
import pkgutil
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


# Python's own modules that no plugin needs: windows, tests and tools
LEFT_OUT = {
    "antigravity",
    "encodings",
    "ensurepip",
    "idlelib",
    "lib2to3",
    "test",
    "this",
    "tkinter",
    "turtle",
    "turtledemo",
    "venv",
}


def inside(name, folders):
    """The modules in a package, found without importing them."""
    for module in pkgutil.iter_modules(folders):
        if not module.name.startswith("_") and module.name not in ("test", "tests"):
            yield f"{name}.{module.name}"
            if module.ispkg:
                yield from inside(f"{name}.{module.name}", [str(Path(f) / module.name) for f in folders])


def standard_library():
    for name in sorted(sys.stdlib_module_names - LEFT_OUT):
        spec = None if name.startswith("_") else importlib.util.find_spec(name)
        if spec:
            yield name
            yield from inside(name, spec.submodule_search_locations or [])


if __name__ == "__main__":
    found = set()
    for plugin in (ROOT / "plugins").glob("*/plugin.py"):
        found.update(imports(plugin.read_text(encoding="utf-8")))
    print("\n".join(sorted({name for name in found if is_module(name)}.union(standard_library()))))
