# SPDX-License-Identifier: GPL-3.0-or-later
"""The folders oncord reads and writes. An empty XDG_* variable counts as unset, as on the C side."""

import os
import sys
import tempfile
from pathlib import Path

# __file__ is no help in a PyInstaller build
ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))


def _dir_from_env(variable, *default):
    return Path(os.environ.get(variable) or Path.home().joinpath(*default)) / "oncord"


def config_dir():
    return _dir_from_env("XDG_CONFIG_HOME", ".config")


def data_dir():
    """On every OS, for plugins' files."""
    return _dir_from_env("XDG_DATA_HOME", ".local", "share")


def cache_dir():
    return _dir_from_env("XDG_CACHE_HOME", ".cache")


def program_data_dir():
    """For downloaded updates."""
    return _dir_from_env("LOCALAPPDATA") if os.name == "nt" else data_dir()


def keep_private():
    """They hold API keys and messages. On Windows they already are private."""
    if os.name == "nt":
        return
    for folder in {config_dir(), data_dir(), cache_dir(), Path.home() / ".local/share/oncord"}:
        try:
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            inside = list(folder.iterdir())
        except OSError:
            continue
        for path in (folder, *inside):
            try:
                mode = path.stat().st_mode
                if mode & 0o077 and (path == folder or not path.is_symlink()):
                    path.chmod(mode & 0o700)
            except OSError:  # gone meanwhile, or not ours
                pass


def log_dir():
    """On Windows %USERPROFILE%\\.local\\share\\oncord, unless ONCORD_DATA_DIR is set."""
    if not os.environ.get("ONCORD_DATA_DIR") and under_test():
        os.environ["ONCORD_DATA_DIR"] = tempfile.mkdtemp(prefix="oncord-test-")
    return Path(os.environ.get("ONCORD_DATA_DIR") or Path.home() / ".local/share/oncord")


def under_test():
    script = Path(sys.argv[0] if sys.argv and sys.argv[0] else ".").resolve()
    return (
        "pytest" in sys.modules
        or script.parent == ROOT / "tests"
        or (script.name.startswith("test") and script.parent.parent == ROOT / "plugins")
    )


def background_work():
    """May oncord start threads and show desktop notifications? Not in tests."""
    return "pytest" not in sys.modules and not os.environ.get("ONCORD_NO_NATIVE_BRIDGE")


def _use_temp_folders():
    """Keeps tests out of the real folders. One the test already chose stays."""
    temp = Path(tempfile.gettempdir()).resolve()
    variables = ["XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME"] + ["LOCALAPPDATA"] * (os.name == "nt")
    for variable in variables:
        if temp not in Path(os.environ.get(variable) or "/").resolve().parents:
            os.environ[variable] = tempfile.mkdtemp(prefix="oncord-test-")


if under_test():
    _use_temp_folders()
