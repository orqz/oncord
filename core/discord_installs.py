# SPDX-License-Identifier: GPL-3.0-or-later
"""Which Discord oncord uses: the normal one, else PTB. Standard library only, as the launchers and the installer use
it. launchers/common.sh has the same rules in bash."""

import collections
import json
import os
import plistlib
import re
import subprocess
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


def _boot_version(root):
    """As phoenix/boot-state says, or None."""
    try:
        state = json.loads((root / "phoenix/boot-state").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    version = state.get("version") if isinstance(state, dict) else None
    return version if isinstance(version, str) and re.fullmatch(r"\d+(\.\d+)+", version) else None


def _mac_bundle_id(discord):
    """The id macOS files this Discord under: its app in /Applications says it, else as Discord names it."""
    for apps in (Path("/Applications"), Path.home() / "Applications"):
        try:
            info = plistlib.loads((apps / f"{discord.label}.app/Contents/Info.plist").read_bytes())
        except (OSError, ValueError):
            continue
        bundle = info.get("CFBundleIdentifier") if isinstance(info, dict) else None
        if isinstance(bundle, str) and bundle:
            return bundle
    return "com.hnc." + discord.program


LAUNCH_SERVICES = r"""
ObjC.import("AppKit");
ObjC.import("CoreServices");
ObjC.bindFunction("LSCopyApplicationURLsForBundleIdentifier", ["id", ["id", "id*"]]);
function run(argv) {
    const found = $.LSCopyApplicationURLsForBundleIdentifier(argv[0], null);
    const out = [];
    for (let i = 0; found && i < found.count; i++) out.push(ObjC.unwrap(found.objectAtIndex(i).path));
    return out.join("\n");
}"""


def _launch_services(discord, root):
    """The phoenix-* folders in Discord's folder that macOS's LaunchServices knows. macOS doesn't let other apps
    read or list the folder, and LaunchServices remembers every Discord.app that ran: its answer needs no
    permission."""
    try:
        done = subprocess.run(
            ["osascript", "-l", "JavaScript", "-e", LAUNCH_SERVICES, _mac_bundle_id(discord)],
            capture_output=True,
            stdin=subprocess.DEVNULL,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    if done.returncode:
        return []
    builds = []
    for path in done.stdout.decode("utf-8", "replace").splitlines():
        app = Path(path)
        if app.name == f"{discord.label}.app" and app.parent.parent == root and app.parent.name.startswith("phoenix-"):
            builds.append(app.parent)
    return builds


def _builds(discord):
    """Its phoenix-* folders, best first. macOS doesn't let other apps look in Discord's folder, and a folder it
    won't show looks empty: phoenix/boot-state names the build that is there then, and when even that can't be
    read (the launcher started from its icon), LaunchServices says where Discord.app ran."""
    root = folder(discord)
    try:
        builds = list(root.glob("phoenix-*"))
    except OSError:
        builds = []
    if not builds and (version := _boot_version(root)):
        builds = [root / f"phoenix-{version}"]
    if not builds and MAC:
        builds = _launch_services(discord, root)
    return sorted(builds, key=version_key, reverse=True)


def phoenixes(discord):
    """[(its folder, program)], best first. A folder without its program is still being downloaded."""
    found = []
    for build in _builds(discord):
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
