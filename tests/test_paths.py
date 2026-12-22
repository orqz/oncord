# SPDX-License-Identifier: GPL-3.0-or-later
"""core/paths.py: every folder with its variable set, unset and empty, and on Windows."""

import os
import sys
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "core"))
import paths

HOME = Path.home()
CASES = [
    ("XDG_CONFIG_HOME", paths.config_dir, HOME / ".config/oncord"),
    ("XDG_DATA_HOME", paths.data_dir, HOME / ".local/share/oncord"),
    ("XDG_CACHE_HOME", paths.cache_dir, HOME / ".cache/oncord"),
]


def test_folders():
    for variable, folder, default in CASES:
        with mock.patch.dict(os.environ, {variable: str(HOME / "else")}):
            assert folder() == HOME / "else/oncord", variable
        with mock.patch.dict(os.environ, {variable: ""}):
            assert folder() == default, variable + " is empty"
        with mock.patch.dict(os.environ):
            del os.environ[variable]
            assert folder() == default, variable + " isn't set"


def test_other_users_are_kept_out():
    if os.name == "nt":
        return
    data = paths.data_dir()
    (data / "badges").mkdir(parents=True)
    for name in ("oncord.log", "run.sh"):
        (data / name).write_text("x")
    data.chmod(0o755)
    (data / "oncord.log").chmod(0o644)
    (data / "run.sh").chmod(0o755)
    outside = data.parent / "outside"
    outside.write_text("x")
    outside.chmod(0o644)
    (data / "link").symlink_to(outside)
    with mock.patch.object(paths.Path, "home", return_value=data.parent):  # never your real folder
        paths.keep_private()
    modes = {p: p.stat().st_mode & 0o777 for p in (data, data / "oncord.log", data / "run.sh", outside)}
    assert list(modes.values()) == [0o700, 0o600, 0o700, 0o644], modes
    assert paths.config_dir().stat().st_mode & 0o777 == 0o700
    start = (paths.ROOT / "core/oncord.py").read_text(encoding="utf-8").split("def start():")[1]
    assert "paths.keep_private()" in start


def test_program_data():
    with mock.patch.dict(os.environ, {"LOCALAPPDATA": str(HOME / "local"), "XDG_DATA_HOME": str(HOME / "xdg")}):
        assert paths.program_data_dir() == HOME / ("local" if os.name == "nt" else "xdg") / "oncord"


def test_log_dir():
    with mock.patch.dict(os.environ, {"ONCORD_DATA_DIR": str(HOME / "logs")}):
        assert paths.log_dir() == HOME / "logs"
    with mock.patch.dict(os.environ, {"ONCORD_DATA_DIR": ""}):  # a test: never your real log
        assert HOME / ".local/share/oncord" != paths.log_dir()


def test_tests_get_temp_folders():
    assert paths.under_test()
    for variable, _folder, default in CASES:
        assert Path(os.environ[variable]) / "oncord" != default


def test_plugin_tests_too():
    root = paths.ROOT
    for script, expected in (
        (root / "plugins/decor/test.py", True),
        (root / "plugins/hide_media/test_native.py", True),
        (root / "plugins/decor/plugin.py", False),
        (root / "core/oncord.py", False),
    ):
        with mock.patch.object(sys, "argv", [str(script)]), mock.patch.dict(sys.modules):
            sys.modules.pop("pytest", None)
            assert paths.under_test() is expected, script


def test_plugins_use_paths():
    """An empty XDG_CONFIG_HOME means "not set", which is easy to miss: only paths.py reads it."""
    for plugin in (Path(__file__).resolve().parent.parent / "plugins").glob("*/plugin.py"):
        assert "XDG_" not in plugin.read_text(encoding="utf-8"), plugin.parent.name + ": use core/paths.py"


if __name__ == "__main__":
    test_folders()
    test_other_users_are_kept_out()
    test_program_data()
    test_log_dir()
    test_tests_get_temp_folders()
    test_plugin_tests_too()
    test_plugins_use_paths()
    print("paths ok")
