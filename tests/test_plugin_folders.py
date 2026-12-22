# SPDX-License-Identifier: GPL-3.0-or-later

import ast
import io
import logging
import os
import sys
import tarfile
import tempfile
from pathlib import Path

import parity_common  # noqa: F401  (loads oncord with temp folders)

import plugin_files
import plugin_info
import plugin_loader
import updater

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = sorted(p.parent for p in (ROOT / "plugins").glob("*/plugin.py"))


def test_every_folder():
    for folder in FOLDERS:
        texts = [
            node.value.value
            for node in ast.parse((folder / "plugin.py").read_text(encoding="utf-8")).body
            if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "DESCRIPTION"
        ]
        readme = (folder / "README.md").read_text(encoding="utf-8")
        assert f"\n{texts[0]}.\n" in readme, f"plugins/{folder.name}/README.md: the description is another one now"
        for file in folder.iterdir():
            if file.is_file():
                assert f"`{file.name}`" in readme or file.name == "README.md", (
                    f"{file.name} isn't in {folder.name}/README.md"
                )
    assert not list((ROOT / "plugins").glob("*.py")), "a plugin is a folder"
    # all of them load, except those that say they can't work on this system (SYSTEMS)
    kept, plugin_info.works_here = plugin_info.works_here, lambda plugin: True
    try:
        everywhere = plugin_loader.load_plugins()
    finally:
        plugin_info.works_here = kept
    assert [p.__name__ for p in everywhere] == [f"oncord_plugin_{f.name}" for f in FOLDERS]
    assert [p.NAME for p in plugin_loader.PLUGINS] == [p.NAME for p in everywhere if plugin_info.works_here(p)]


def test_single_files():
    """Your own single file is loaded; one left beside its folder isn't."""
    root = Path(tempfile.mkdtemp(prefix="oncord-folders-"))
    folder = root / "plugins"
    for name in ("alpha/plugin.py", "alpha.py", "beta/plugin.py", "alpha_two.py", "_helper.py", "empty/notes.txt"):
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(f"NAME = {name!r}\n")
    assert plugin_files.find_plugins(folder) == (
        [
            ("alpha", folder / "alpha" / "plugin.py"),
            ("alpha_two", folder / "alpha_two.py"),
            ("beta", folder / "beta" / "plugin.py"),
        ],
        ["alpha.py"],
    )
    lines = []
    handler = logging.Handler()
    handler.emit = lambda record: lines.append(record.getMessage())
    kept, plugin_loader.ROOT = plugin_loader.ROOT, root
    plugin_loader.log.addHandler(handler)
    try:
        assert [p.NAME for p in plugin_loader.load_plugins()] == ["alpha/plugin.py", "alpha_two.py", "beta/plugin.py"]
    finally:
        plugin_loader.ROOT = kept
        plugin_loader.log.removeHandler(handler)
    assert "left over from an older oncord, not loaded: alpha.py" in lines, lines


def test_update_from_single_files():
    """core/updater.py: its loop is the same as in v0.1.6, whose updater does this update."""
    if os.name == "nt":
        return
    root = Path(tempfile.mkdtemp(prefix="oncord-update-"))
    app, archive = root / "app", root / "oncord-update-linux.tar.gz"
    (app / "plugins" / "__pycache__").mkdir(parents=True)
    (app / "VERSION").write_text("0.1.6")
    for folder in FOLDERS:
        (app / "plugins" / f"{folder.name}.py").write_text("NAME = 'old'\n")
    (app / "plugins" / "clear_urls_rules.json").write_text("{}")
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(ROOT / "plugins", "oncord/plugins")
        for name, text in {"VERSION": "0.2.0", "oncord": "#!/bin/sh\n", "install.sh": "true\n"}.items():
            info = tarfile.TarInfo(f"oncord/{name}")
            info.size = len(text)
            tar.addfile(info, io.BytesIO(text.encode()))
    kept, updater.ROOT = updater.ROOT, app
    try:
        updater.apply_linux(archive.as_uri(), "0.2.0")
    finally:
        updater.ROOT = kept
    assert (app / "VERSION").read_text(encoding="utf-8") == "0.2.0"
    assert not [p.name for p in (app / "plugins").iterdir() if p.is_file()], "old single files are still there"
    found, left_out = plugin_files.find_plugins(app / "plugins")
    assert [name for name, _ in found] == [f.name for f in FOLDERS] and not left_out


def test_installers_clear_first():
    setup = (ROOT / "windows" / "installer.nsi").read_text(encoding="utf-8")
    assert setup.index(r'RMDir /r "$INSTDIR\proxy"') < setup.index('File /r "proxy"')
    script = (ROOT / "site" / "install.sh").read_text(encoding="utf-8")
    assert script.index("-exec rm -rf {} +") < script.index('cp -r "$tmp/oncord/." "$DEST/"')


if __name__ == "__main__":
    test_every_folder()
    test_single_files()
    test_update_from_single_files()
    test_installers_clear_first()
    print("plugin folders ok", file=sys.stderr)
