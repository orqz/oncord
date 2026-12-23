# SPDX-License-Identifier: GPL-3.0-or-later
"""Exports the settings to one file and imports it again, here or on another PC.

{"oncord_backup": 1, "version": "0.1.6", "settings": {...}, "quickcss": "..." or null, "themes": {name: text}}

Secrets and account data (LEFT_OUT, _looks_secret) are never exported; importing keeps this PC's.
"""

import base64
import datetime
import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import paths
import settings_store
import themes
import updater
from files import retry
from logs import log, what

FORMAT = 1  # raise it when an older oncord couldn't load the file, also for a new key in SHAPES
MAX_BYTES = 64 * 1024 * 1024
MAX_DEPTH = 40
KEYS = {"oncord_backup", "version", "settings", "quickcss", "themes"}


class BadBackup(ValueError):
    """The message is shown to the user."""


# what stays on this PC

# (plugin, setting) -> what it is
LEFT_OUT = {
    ("GifProviderSwitcher", "giphyKey"): "Giphy API key",
    ("MusicRichPresence", "apiKey"): "Last.fm API key",
    ("BetterSessions", "known"): "IDs of your logins",
    ("BetterSessions", "devices"): "Your logins and where they are",
    ("BetterSessions", "names"): "Names you gave your logins",
    ("IgnoreActivities", "seen"): "Games and apps you used lately",
    ("RelationshipNotifier", "known"): "Saved list of your friends and servers",
}
LEFT_OUT_TEXT = (
    "Leaves out API keys and other secrets you gave to plugins, your list of logins, "
    "the games you played lately, and your saved list of friends and servers."
)
# secrets of any other plugin, custom ones too
_SECRET_NAME = re.compile(
    r"token|secret|passw(or)?d|webhook|api[_-]?key|(?<!hot)(?<!shortcut)key$|credential|cookie"
    r"|bearer|auth(?!or)|session|login",
    re.I,
)
_SECRET_VALUE = re.compile(
    r"/api/(v\d+/)?webhooks/\d+/"  # whoever has the address can post
    r"|\b[\w-]{23,30}\.[\w-]{6}\.[\w-]{27,}|\bmfa\.[\w-]{20,}"  # a Discord token
    r"|://[^/\s:@]+:[^/\s@]+@"  # an address with a password
    r"|[?&](access_token|token|api_?key|key|secret)=[^&\s]",
    re.I,
)


def _looks_secret(name, value):
    todo = [(name, value, 0)]
    while todo:
        name, value, depth = todo.pop()
        if depth > MAX_DEPTH:
            raise BadBackup("A plugin's settings are nested too deeply.")
        if isinstance(value, dict):
            todo += [(str(k), v, depth + 1) for k, v in value.items()]
        elif isinstance(value, list):
            todo += [(name, v, depth + 1) for v in value]
        elif isinstance(value, str) and value and (_SECRET_NAME.search(name) or _SECRET_VALUE.search(value)):
            return True
    return False


def _split(settings):
    """(settings without the secrets, {(plugin, setting): secret})."""
    config = settings.get("config")
    if not isinstance(config, dict):
        return dict(settings), {}
    shared, secrets = {}, {}
    for plugin, values in config.items():
        if not isinstance(values, dict):
            continue
        shared[plugin] = {}
        for key, value in values.items():
            if (plugin, key) in LEFT_OUT or _looks_secret(key, value):
                secrets[plugin, key] = value
            else:
                shared[plugin][key] = value
    return dict(settings, config=shared), secrets


def _is_bool(value):
    return isinstance(value, bool)


def _is_table(value, fits):
    return isinstance(value, dict) and len(value) <= 2000 and all(len(k) <= 100 and fits(v) for k, v in value.items())


SHAPES = {
    "plugins": lambda v: _is_table(v, _is_bool),
    "config": lambda v: _is_table(v, lambda values: isinstance(values, dict)),
    "ui": lambda v: _is_table(v, lambda x: isinstance(x, (bool, int, float, str))),
    "themes": lambda v: isinstance(v, list) and len(v) <= 1000 and all(themes.safe_name(n) for n in v),
    "auto_update": _is_bool,
    "test_versions": _is_bool,
    "debug": _is_bool,
    "load_notification": _is_bool,
    "phoenix_access": _is_bool,
}


# saving


def _text(path):
    """Bytes that aren't UTF-8 survive the way there and back."""
    return retry(path.read_bytes).decode("utf-8", errors="surrogateescape")


def _css():
    return paths.config_dir() / "quickcss.css"


def _snapshot(settings, everything=False):
    """The backup's text. everything: include theme files over themes.MAX_BYTES."""
    settings = {key: settings[key] for key, fits in SHAPES.items() if key in settings and fits(settings[key])}
    folder = themes.folder()
    data = {
        "oncord_backup": FORMAT,
        "version": updater.current_version(),
        "settings": _split(settings)[0],
        "quickcss": _text(_css()) if _css().is_file() else None,
        "themes": {
            name: _text(folder / name)
            for name in themes.files()
            if everything or (folder / name).stat().st_size <= themes.MAX_BYTES
        },
    }
    return json.dumps(data, indent=2) + "\n"


def _write_new(folder, stem, text):
    """Write folder/stem.json, or "stem (2).json" and so on. Never overwrites."""
    folder.mkdir(parents=True, exist_ok=True)
    for number in range(1, 10000):
        path = folder / (f"{stem}.json" if number == 1 else f"{stem} ({number}).json")
        try:
            f = open(path, "x", encoding="utf-8", newline="\n")
        except FileExistsError:
            continue
        try:
            with f:
                f.write(text)
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return path
    raise OSError("too many backups in that folder")


def _system_downloads():
    """The Downloads folder as set in the system (it can be moved), or None."""
    try:
        if os.name == "nt":
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
            ) as key:
                value = winreg.QueryValueEx(key, "{374DE290-123F-4565-9164-39C4925E476B}")[0]
            return Path(os.path.expandvars(value))
        if sys.platform != "darwin":
            dirs = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "user-dirs.dirs"
            line = re.search(r'^XDG_DOWNLOAD_DIR="(.+)"', dirs.read_text(encoding="utf-8"), re.M)
            if line:
                return Path(line.group(1).replace("$HOME", str(Path.home())))
    except (OSError, ValueError, TypeError):
        pass
    return None


def _downloads():
    """The Downloads folder, or home if there is none."""
    moved = None if paths.under_test() else _system_downloads()  # tests never touch the real one
    for folder in (moved, Path.home() / "Downloads"):
        if folder and folder.is_absolute() and folder.is_dir():
            return folder
    return Path.home()


def _today():
    return datetime.date.today().isoformat()


def export_settings():
    """Write oncord-backup-<date>.json to Downloads; returns its path. Raises OSError."""
    try:
        text = _snapshot(settings_store.read_settings())
    except ValueError as e:
        raise OSError(f"settings.json can't be saved: {e}") from e
    if len(text) > MAX_BYTES:  # all ASCII, so characters are bytes
        raise OSError("the themes are too big for one backup")
    return _write_new(_downloads(), f"oncord-backup-{_today()}", text)


# the system's open-file window

PICK_TIMEOUT = 10 * 60  # seconds, then the window closes
_picking = threading.Lock()

# Base64, so the console code page can't mangle the path. The proxy has no window, so Windows would open the dialog
# behind Discord. Its owner is a form nobody sees, but really shown: that has a taskbar button, and making it topmost
# again lifts the dialog too, once that is up.
_PICK_PS = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$top = New-Object System.Windows.Forms.Form
$top.Text = 'Choose an oncord backup'
$top.FormBorderStyle = 'None'
$top.StartPosition = 'CenterScreen'
$top.Size = New-Object System.Drawing.Size 1, 1
$top.Opacity = 0
$top.TopMost = $true
$top.Show()
$top.Activate()
$lift = New-Object System.Windows.Forms.Timer
$lift.Interval = 300
$lift.add_Tick({
    $top.TopMost = $false
    $top.TopMost = $true
    if (++$script:lifts -ge 10) { $lift.Stop() }
})
$lift.Start()
$ask = New-Object System.Windows.Forms.OpenFileDialog
$ask.Title = 'Choose an oncord backup'
$ask.Filter = 'oncord backup (*.json)|*.json'
$ask.InitialDirectory = $env:ONCORD_PICK_FOLDER
if ($ask.ShowDialog($top) -eq [System.Windows.Forms.DialogResult]::OK) {
    [Console]::Out.Write([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($ask.FileName)))
}
"""


def _run(cmd, **more):
    """A program's stdout, or None if it's missing, failed, was cancelled or timed out."""
    try:
        done = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=PICK_TIMEOUT,
            **more,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        log.warning("open-file window: %s", type(e).__name__)
        return None
    return done.stdout if done.returncode == 0 else None


def _ask_windows(start):
    ps = shutil.which("powershell") or os.path.join(
        os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe"
    )
    out = _run(
        [ps, "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-Command", _PICK_PS],
        env=dict(os.environ, ONCORD_PICK_FOLDER=str(start)),
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
    )
    return base64.b64decode(out or b"")


def _ask_mac(start):
    # the folder is passed as an argument, never put into the script
    return _run(
        [
            "osascript",
            "-e",
            "on run {start}",
            "-e",
            'set picked to choose file with prompt "Choose an oncord backup" of type {"json", "public.json"} '
            "default location (POSIX file start)",
            "-e",
            "return POSIX path of picked",
            "-e",
            "end run",
            str(start),
        ]
    )


def _ask_linux(start):
    if shutil.which("zenity"):
        return _run(
            [
                "zenity",
                "--file-selection",
                "--title=Choose an oncord backup",
                f"--filename={start}/",
                "--file-filter=oncord backup | *.json",
            ]
        )
    if shutil.which("kdialog"):
        return _run(["kdialog", "--title", "Choose an oncord backup", "--getopenfilename", str(start), "*.json"])
    log.warning("open-file window: it needs zenity or kdialog")
    return None


def pick_file():
    """The .json picked in the system's file dialog, or None. Blocks up to PICK_TIMEOUT: call it on its own
    thread."""
    if not _picking.acquire(blocking=False):
        return None
    try:
        ask = {"win32": _ask_windows, "darwin": _ask_mac}.get(sys.platform, _ask_linux)
        name = (ask(_downloads()) or b"").rstrip(b"\r\n").decode("utf-8", errors="surrogateescape")
        return Path(name) if name.lower().endswith(".json") else None
    except ValueError:
        return None
    finally:
        _picking.release()


# loading


def _number(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError(text)
    return value


def _whole(text):
    if len(text) > 30:
        raise ValueError(text)
    return int(text)


def _load(path):
    """Read and validate a backup: (settings, {path: bytes to write}). Raises BadBackup."""
    path = Path(path)
    not_one = "That file isn't an oncord backup."
    try:
        with open(path, "rb") as f:
            raw = f.read(MAX_BYTES + 1)
    except (OSError, ValueError) as e:
        raise BadBackup("That file couldn't be opened.") from e
    if len(raw) > MAX_BYTES:
        raise BadBackup("That file is too big to be an oncord backup.")
    try:
        data = json.loads(raw.decode("utf-8-sig"), parse_float=_number, parse_int=_whole, parse_constant=_number)
    except (ValueError, RecursionError) as e:
        raise BadBackup(not_one) from e
    version = data.get("oncord_backup") if isinstance(data, dict) else None
    if type(version) is not int or version < 1:
        raise BadBackup(not_one)
    if version > FORMAT:
        raise BadBackup("That backup is from a newer oncord. Update oncord first.")

    damaged = "That backup is damaged or was changed."
    settings, css, sheets = data.get("settings"), data.get("quickcss"), data.get("themes")
    if (
        set(data) != KEYS
        or not isinstance(data["version"], str)
        or not isinstance(settings, dict)
        or not (css is None or isinstance(css, str))
        or not isinstance(sheets, dict)
    ):
        raise BadBackup(damaged)
    if not all(key in SHAPES and SHAPES[key](value) for key, value in settings.items()):
        raise BadBackup(damaged)
    if len({name.casefold() for name in sheets}) != len(sheets) or not all(
        themes.safe_name(name) and isinstance(text, str) for name, text in sheets.items()
    ):
        raise BadBackup(damaged)
    texts = {themes.folder() / name: text for name, text in sheets.items()}
    if css is not None:
        texts[_css()] = css
    try:
        settings = _split(settings)[0]
        json.dumps(settings, ensure_ascii=False).encode("utf-8")  # it must be writable to settings.json
        return settings, {p: text.encode("utf-8", errors="surrogateescape") for p, text in texts.items()}
    except (ValueError, RecursionError) as e:
        raise BadBackup(damaged) from e


def _merge(data, new):
    """Put new's settings into data; data's secrets and unknown keys stay."""
    secrets = _split(data)[1]
    for key in SHAPES:
        data.pop(key, None)
    data.update({"plugins": {}}, **new)
    for (plugin, key), value in secrets.items():
        data.setdefault("config", {}).setdefault(plugin, {})[key] = value


def _replace(settings, contents):
    """On an error, everything is rolled back and it raises."""
    before = {path: retry(path.read_bytes) if path.is_file() else None for path in contents}
    staged, swapped = {}, []
    try:
        for path, content in contents.items():
            staged[path] = path.with_name(f"{path.name}.{os.getpid()}-import.tmp")
            staged[path].write_bytes(content)
        for path, tmp in staged.items():
            retry(lambda tmp=tmp, path=path: os.replace(tmp, path))
            swapped.append(path)
        settings_store.edit_settings(lambda data: _merge(data, settings))
    except BaseException:
        for path in swapped:
            try:
                if before[path] is None:
                    path.unlink(missing_ok=True)
                else:
                    path.write_bytes(before[path])
            except OSError as e:
                log.error("import: couldn't put %s back: %s", path.name, e)
        raise
    finally:
        for tmp in staged.values():
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass


_importing = threading.Lock()


def import_settings(path):
    """(worked, message for the user). The current settings are saved beside settings.json first.
    Themes that aren't in the backup stay in the folder, switched off.
    """
    with _importing:
        try:
            settings, contents = _load(path)
        except BadBackup as e:
            return False, str(e)
        except OSError:
            return False, "The themes folder couldn't be opened. Nothing was changed."
        try:
            try:
                now = settings_store.read_settings()
            except ValueError:  # broken; edit_settings keeps a copy
                now = {}
            kept = _write_new(
                settings_store.CONFIG.parent, f"before-import-{_today()}", _snapshot(now, everything=True)
            )
        except (OSError, ValueError) as e:
            log.warning("import: couldn't save the current settings: %s", e)
            return False, "Your current settings couldn't be saved first. Nothing was changed."
        try:
            _replace(settings, contents)
        except Exception as e:
            log.warning("import: %s", what(e))
            return False, "The settings couldn't be written. Your old ones are still there."
    log.info("settings imported; the old ones are in %s", kept.name)
    return True, "Restored. Restart Discord to apply everything."
