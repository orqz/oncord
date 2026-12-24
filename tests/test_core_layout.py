# SPDX-License-Identifier: GPL-3.0-or-later
"""How core/ is put together: names that can't clash, modules that import on their own, and what the frozen
Windows builds include."""

import ast
import importlib.metadata
import subprocess
import sys
from pathlib import Path

import parity_common  # noqa: F401  (loads oncord with temp folders)

import oncord
import oncord_api

ROOT = Path(__file__).resolve().parent.parent
MODULES = {p.stem: p for p in (ROOT / "core").glob("*.py")}


def test_no_name_clashes():
    """core/ comes first on sys.path: a module called like another one would hide it."""
    others = {
        "the standard library": set(sys.stdlib_module_names),
        "plugins/": {"plugin", "test", "test_native"},
        "an installed package": set(importlib.metadata.packages_distributions()),
    }
    for where, names in others.items():
        assert not names & set(MODULES), f"also in {where}: {sorted(names & set(MODULES))}"


def test_each_module_imports_first():
    """No import order is needed (a circular import only works one way round)."""
    code = "import sys; sys.path.insert(0, sys.argv[1]); __import__(sys.argv[2])"
    env = dict(parity_common.os.environ)
    running = {
        name: subprocess.Popen(
            [sys.executable, "-c", code, str(ROOT / "core"), name], env=env, stderr=subprocess.PIPE, text=True
        )
        for name in MODULES
    }
    failed = [name + ": " + p.communicate()[1][-300:] for name, p in running.items() if p.wait()]
    assert not failed, "\n".join(failed)


def test_facades():
    for front in (oncord, oncord_api):
        owner = {}
        for part in front._parts:
            for name, value in vars(part).items():
                if not name.startswith("__"):
                    first = owner.setdefault(name, value)
                    assert first is value, f"{front.__name__}.{name} means two things ({part.__name__})"
    kept, oncord.RESTART_DELAY = oncord.RESTART_DELAY, 7
    import plugin_switch

    assert plugin_switch.RESTART_DELAY == 7 == oncord.RESTART_DELAY
    oncord.RESTART_DELAY = kept
    try:
        _ = oncord.no_such_name
        raise AssertionError("a name nobody has")
    except AttributeError:
        pass


def _core_imports(name, seen):
    """name and every core module it imports, directly or not."""
    if name in seen or name not in MODULES:
        return seen
    seen.add(name)
    for node in ast.walk(ast.parse(MODULES[name].read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            for alias in node.names:
                _core_imports(alias.name, seen)
        elif isinstance(node, ast.ImportFrom):
            _core_imports(node.module, seen)
    return seen


def test_run_on_their_own():
    """The launchers run these without a virtual environment, or without the rest of core/."""
    assert _core_imports("launcher", set()) == {"launcher", "discord_installs"}
    assert _core_imports("proxy_args", set()) == {"proxy_args"}
    assert _core_imports("updater", set()) == {"updater", "paths", "git_update"}  # oncord.exe: no mitmproxy
    assert _core_imports("update_command", set()) == {"update_command", "updater", "paths", "git_update"}
    assert _core_imports("discord_window", set()) == {"discord_window"}
    build = (ROOT / "windows" / "build.ps1").read_text(encoding="utf-8")
    assert '"launcher", "discord_installs", "updater", "proxy_args", "discord_window"' in build, (
        "what windows/oncord.py loads by name"
    )


def test_logo_comes_along():
    """The launcher's shortcuts may use a file in assets/ as their icon, on Linux and macOS."""
    assert (ROOT / "assets" / "icon-256.png").is_file()
    release = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    copies = [line.split() for line in release.splitlines() if line.strip().startswith(("cp -r core", "cp -R core"))]
    assert len(copies) == 2 and all("assets" in words for words in copies), "the Linux and macOS archives"


if __name__ == "__main__":
    test_no_name_clashes()
    test_each_module_imports_first()
    test_facades()
    test_run_on_their_own()
    test_logo_comes_along()
    print("core layout ok")
