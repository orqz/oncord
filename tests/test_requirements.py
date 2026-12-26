# SPDX-License-Identifier: GPL-3.0-or-later
"""Every library oncord imports is in a requirements file, and a background thread's error reaches oncord.log."""

import ast
import os
import re
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = {"PIL": "pillow"}  # imported by another name than it is installed by
FOLDERS = {
    "core": ["requirements.txt"],
    "plugins": ["requirements.txt"],
    "windows": ["requirements.txt", "requirements-windows.txt"],
}


def required(files):
    lines = "\n".join((ROOT / f).read_text(encoding="utf-8") for f in files)
    return {name.lower() for name in re.findall(r"^([A-Za-z0-9_.-]+)==", lines, re.M)}


def imported(path):
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            yield from (alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            yield node.module.split(".")[0]


ours = {p.stem for folder in FOLDERS for p in (ROOT / folder).rglob("*.py")}
missing = {
    f"{path.relative_to(ROOT)}: {name}"
    for folder, files in FOLDERS.items()
    for path in (ROOT / folder).rglob("*.py")
    for name in imported(path)
    if not path.name.startswith("test")
    if name not in sys.stdlib_module_names
    and name not in ours
    and PACKAGE.get(name, name).lower() not in required(files)
}
assert not missing, f"imported, but in no requirements file: {sorted(missing)}"

os.environ["ONCORD_DATA_DIR"] = tempfile.mkdtemp(prefix="oncord-test-")  # never your real log
sys.path.insert(0, str(ROOT / "core"))
import logs

thread = threading.Thread(target=lambda: 1 / 0, name="oncord-test")
thread.start()
thread.join()
text = logs.LOG_FILE.read_text(encoding="utf-8")
assert "oncord-test stopped" in text and "ZeroDivisionError" in text, text[-500:]
print("requirements ok")
