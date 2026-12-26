# SPDX-License-Identifier: GPL-3.0-or-later
"""Saves files in Downloads the way a browser does."""

import http.client
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import paths


def system_folder():
    """As set in the system, since it can be moved."""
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


def folder():
    moved = None if paths.under_test() else system_folder()
    for place in (moved, Path.home() / "Downloads"):
        if place and place.is_absolute() and place.is_dir():
            return place
    return Path.home()


def safe_name(name):
    """A file name that every system takes and that stays in its folder."""
    name = re.sub(r'[\x00-\x1f\x7f<>:"/\\|?*\u202a-\u202e\u2066-\u2069]', "_", str(name)).strip(" .")
    if re.match(r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\.|$)", name):
        name = "_" + name
    stem, dot, ending = name.rpartition(".")
    if len(name) > 150:
        name = f"{stem[: 149 - len(ending)]}.{ending}" if dot and len(ending) < 20 else name[:150]
    return name or "file"


def new_file(place, name):
    """Never overwrites: "name (2).ext" and so on."""
    stem, dot, ending = name.rpartition(".")
    for number in range(1, 10000):
        numbered = f"{stem} ({number}).{ending}" if dot and stem else f"{name} ({number})"
        try:
            return open(place / (name if number == 1 else numbered), "xb")
        except FileExistsError:
            continue
    raise OSError("too many files with that name")


def mark_from_web(path):
    """As browsers do, so the system asks before running it."""
    try:
        if os.name == "nt":
            with open(f"{path}:Zone.Identifier", "w", encoding="ascii") as f:
                f.write("[ZoneTransfer]\r\nZoneId=3\r\n")
        elif sys.platform == "darwin":
            mark = f"0081;{int(time.time()):x};oncord;"
            subprocess.run(["xattr", "-w", "com.apple.quarantine", mark, str(path)], capture_output=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        pass  # a disk that can't keep such marks


def save(url, name):
    """Returns its path. OSError if it fails, and nothing is left then."""
    req = urllib.request.Request(url, headers={"user-agent": "oncord"})
    with urllib.request.urlopen(req, timeout=30) as answer, new_file(folder(), safe_name(name)) as f:
        path = Path(f.name)
        try:
            mark_from_web(path)
            shutil.copyfileobj(answer, f, 1 << 18)
            size = answer.headers.get("content-length")
            if size and size.isdigit() and f.tell() != int(size):
                raise OSError("the download broke off")
        except BaseException as error:
            f.close()
            path.unlink(missing_ok=True)
            if isinstance(error, http.client.HTTPException):
                raise OSError(str(error)) from error
            raise
    return path
