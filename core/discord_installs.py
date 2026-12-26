# SPDX-License-Identifier: GPL-3.0-or-later
"""Which Discord oncord uses: the normal one, else PTB. Standard library only, as the launchers and the installer use
it. launchers/common.sh has the same rules in bash."""

import collections
import json
import os
import plistlib
import re
import sys
from pathlib import Path

WINDOWS = sys.platform == "win32"
MAC = sys.platform == "darwin"

# key: in launcher.json. program: its .exe, its folder on Windows and its value in the Run key. data: its folder on
# Linux and macOS. command: on Linux, also its .desktop file.
Discord = collections.namedtuple("Discord", "key label program data command")
STABLE = Discord("stable", "Discord", "Discord", "discord", "discord")
PTB = Discord("ptb", "Discord PTB", "DiscordPTB", "discordptb", "discord-ptb")
CANARY = Discord("canary", "Discord Canary", "DiscordCanary", "discordcanary", "discord-canary")
ALL = (STABLE, PTB, CANARY)

CANARY_WORKS = False  # also in launchers/common.sh. ONCORD_CANARY=1 turns it on for a test
NO_CANARY = "oncord doesn't work with Discord Canary yet: it needs Phoenix in the normal Discord or Discord PTB."


def allowed():
    return ALL if CANARY_WORKS or os.environ.get("ONCORD_CANARY") == "1" else (STABLE, PTB)


def folder(discord):
    if WINDOWS:
        return Path(os.environ.get("LOCALAPPDATA", Path.home())) / discord.program
    if MAC:
        return Path.home() / "Library/Application Support" / discord.data
    return Path.home() / ".config" / discord.data


def version_key(path):
    # as numbers: phoenix-2.0.101989 > phoenix-2.0.99999
    return [int(n) for n in re.findall(r"\d+", Path(path).name)]


def _set_up_folders():
    """Where DiscordPhoenixSetup.exe put it, from its entry under Apps & features."""
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall\DiscordPhoenix"
        ) as k:
            place = Path(winreg.QueryValueEx(k, "InstallLocation")[0])
        return [place, *sorted((d for d in place.iterdir() if d.is_dir()), key=version_key, reverse=True)]
    except (ImportError, OSError):
        return []


def _is_phoenix_app(app):
    """Phoenix has a Media Engine helper; the Electron Discord doesn't."""
    return (app / f"Contents/Helpers/{app.stem} Helper (Media Engine).app").is_dir()


def phoenixes(discord):
    """[(its folder, program)], best first. A folder without its program is still being downloaded."""
    found = []
    for build in sorted(folder(discord).glob("phoenix-*"), key=version_key, reverse=True):
        if WINDOWS:
            programs = [build / f"{discord.program}.exe"]
        elif MAC:
            programs = [build / f"{discord.label}.app", *build.glob(f"*/{discord.label}.app")]
        else:
            programs = [build / "bin/discord-phoenix"]
        found += [(build, p) for p in programs if p.exists()][:1]
    if WINDOWS and discord == STABLE:
        found += [(d, d / "Discord.exe") for d in _set_up_folders() if (d / "Discord.exe").exists()]
    if MAC:
        apps = [d / f"{discord.label}.app" for d in (Path("/Applications"), Path.home() / "Applications")]
        found += [(app, app) for app in apps if _is_phoenix_app(app)]
    return found


def version(folder):
    """The version of a Phoenix in this folder, or "?"."""
    name = folder.name
    if folder.suffix == ".app":
        try:
            name = plistlib.loads((folder / "Contents/Info.plist").read_bytes())["CFBundleShortVersionString"]
        except (OSError, ValueError, KeyError):
            return "?"
    found = re.search(r"\d+(\.\d+)+", name)
    return found[0] if found else "?"


def of_program(path):
    name = re.sub(r"\.(exe|app)$", "", Path(path).name, flags=re.I).lower()
    return next((d for d in ALL if name in (d.program.lower(), d.label.lower())), STABLE)


def recorded(manifest):
    """The Discord whose shortcuts open oncord now, or None."""
    if not Path(manifest).exists():
        return None
    try:
        key = json.loads(Path(manifest).read_text(encoding="utf-8")).get("discord")
    except (OSError, ValueError, AttributeError):
        key = None  # damaged: as if it named none
    return next((d for d in ALL if d.key == key), STABLE)


def _choice(before):
    return ALL[: ALL.index(before) + 1] if before and folder(before).is_dir() else ALL


def used(before=None):
    """before: the recorded one. While that is still there, one further down the list isn't used, so a normal Discord
    that just lost its Phoenix never becomes a Canary."""
    return next((d for d in _choice(before) if d in allowed() and phoenixes(d)), None)


def only_canary(before=None):
    """Then NO_CANARY says why oncord doesn't start."""
    left_out = CANARY not in allowed() and CANARY in _choice(before)
    return left_out and not used(before) and bool(phoenixes(CANARY))
