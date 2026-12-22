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
    test_program_data()
    test_log_dir()
    test_tests_get_temp_folders()
    test_plugin_tests_too()
    test_plugins_use_paths()
    print("paths ok")
