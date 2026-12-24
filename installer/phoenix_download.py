# SPDX-License-Identifier: GPL-3.0-or-later
"""Gets Discord Phoenix for someone who only has the normal Discord, with Discord's own updater_bootstrap:

    updater_bootstrap --no-gui --distribution phoenix <Discord's folder> stable

It names the folder phoenix-<version> only once it is complete; its last line is that name. It starts nothing and
doesn't change which Discord the launcher opens. Older Discords, Flatpak and Snap don't have it where we could use it:
see why_not().
"""

import os
import queue
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import discord_installs

WINDOWS = sys.platform == "win32"
MAC = sys.platform == "darwin"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PHOENIX = "discord-phoenix"  # its process on Linux
TOOL = "updater_bootstrap.exe" if WINDOWS else "updater_bootstrap"
NEEDS_MB = 2000  # the download and what comes out of it are there together for a moment
SILENCE = 300  # seconds without a word from the tool before we give up
CLOSING = 15  # seconds Discord gets to close

OFFER = "You have Discord, but not Discord Phoenix. Discord's own launcher can download it (about 300 MB)."
NO_DISCORD = "No Discord found. Install Discord, open it once, then press Refresh."
INSTALL_NORMAL = "Install the normal Discord from discord.com, open it once, then press Refresh."
ONLY_TEST = "oncord needs a Discord with Phoenix, and {} doesn't have it yet. " + INSTALL_NORMAL
OLD_DISCORD = (
    "This Discord can't download Phoenix yet. Open it once so it updates itself, then press Refresh. "
    "If that doesn't help, install Discord again from discord.com."
)
LINUX_PACKAGE = (
    "This Discord package comes without Discord's downloader, so it can't get Phoenix. "
    "Install the .deb or .tar.gz from discord.com, then press Refresh."
)
SANDBOXED = (
    "{} keeps Discord in its own folder, where oncord can't work. "
    "Install the .deb or .tar.gz from discord.com, or your distribution's package, then press Refresh."
)


class Cancelled(Exception):
    pass


class StillOpen(Exception):
    """Discord was asked to close and didn't."""


def discord_folder():
    """Where the normal Discord keeps its versions: the only one we get Phoenix for."""
    return discord_installs.folder(discord_installs.STABLE)


def _version(path):
    return [int(n) for n in re.findall(r"\d+", path.name)]


def _program_folders():
    """The folders Discord's tool can be in, best first."""
    if WINDOWS:
        return sorted(discord_folder().glob("app-*"), key=_version, reverse=True)
    if MAC:
        return [d / "Discord.app/Contents/Helpers" for d in (Path("/Applications"), Path.home() / "Applications")]
    commands = [Path(d) / "discord" for d in os.environ.get("PATH", "").split(os.pathsep) if d]
    commands += [Path(d) / "discord" for d in ("/usr/share/discord", "/opt/discord", "/opt/Discord")]
    return [c.resolve().parent for c in commands if c.exists()]


def tool():
    """Discord's updater_bootstrap, or None."""
    found = (folder / TOOL for folder in _program_folders())
    return next((t for t in found if t.is_file() and os.access(t, os.X_OK)), None)


def _packaged_discord():
    """Is there a Discord on this Linux that came without the tool?"""
    if any(discord_folder().glob("app-*")):
        return True
    command = shutil.which("discord")
    try:
        # `oncord inject` puts a script of ours in front of Discord's command
        return bool(command) and b"# oncord-launcher:" not in Path(command).read_bytes()[:4096]
    except OSError:
        return True


def _no_discord():
    """No normal Discord: is one of its test versions here?"""
    test = next((d for d in discord_installs.ALL[1:] if discord_installs.folder(d).is_dir()), None)
    if test and test not in discord_installs.allowed():
        return f"{discord_installs.NO_CANARY} {INSTALL_NORMAL}"
    return ONLY_TEST.format(test.label) if test else NO_DISCORD


def _about_canary(text):
    """With only Canary's Phoenix here, first says why that one won't do."""
    no = discord_installs.NO_CANARY
    return f"{no} {text}" if discord_installs.only_canary() and no not in text else text


def offer():
    return _about_canary(OFFER)


def why_not():
    """Why Phoenix can't be downloaded here, in words for the window; None if it can."""
    why = _why_not()
    return why and _about_canary(why)


def _why_not():
    if tool():
        return None
    if WINDOWS:
        return OLD_DISCORD if _program_folders() else _no_discord()
    if MAC:
        return OLD_DISCORD if any(f.parents[1].exists() for f in _program_folders()) else _no_discord()
    flatpaks = (Path("/var/lib/flatpak"), Path.home() / ".local/share/flatpak")
    if any((f / "app/com.discordapp.Discord").exists() for f in flatpaks):
        return SANDBOXED.format("Flatpak")
    if Path("/snap/discord").exists():
        return SANDBOXED.format("Snap")
    return LINUX_PACKAGE if _packaged_discord() else _no_discord()


# closing Discord, so its updater and the tool don't both write its list of versions


def _output(cmd, **env):
    try:
        r = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            errors="replace",
            stdin=subprocess.DEVNULL,
            creationflags=NO_WINDOW,
            timeout=30,
            env={**os.environ, **env},
        )
        return r.stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _linux_pids(root):
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            if not os.readlink(proc / "exe").startswith(f"{root}/"):
                continue
            if b"--type=" not in (proc / "cmdline").read_bytes():  # not one of its helpers
                yield int(proc.name)
        except OSError:  # it ended, or it's someone else's
            pass


def phoenix_pids(others):
    """On Linux: every Phoenix of this user, except those of these other Discords. They all have one name."""
    skip = tuple(f"{discord_installs.folder(d).resolve()}/" for d in others)
    found = []
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            exe = os.readlink(proc / "exe")
        except OSError:  # it ended, or it's someone else's
            continue
        if Path(exe).name.split(" ")[0] == PHOENIX and not exe.startswith(skip):  # or "... (deleted)"
            found.append(int(proc.name))
    return found


def running():
    """The process ids of this user's open Discord: programs in Discord's own folders."""
    root = discord_folder().resolve()
    if WINDOWS:
        ask = (
            "Get-Process | Where-Object { $_.Path -and "
            "$_.Path.StartsWith($env:DISCORD_FOLDER + '\\', 'OrdinalIgnoreCase') } | ForEach-Object { $_.Id }"
        )
        found = _output(["powershell", "-NoProfile", "-NonInteractive", "-Command", ask], DISCORD_FOLDER=str(root))
        return [int(n) for n in found.split() if n.isdigit()]
    if MAC:  # ps -x: this user's; a helper is another program inside Discord.app
        ours = (f"{root}/", *(f"{f.parents[1]}/" for f in _program_folders()))
        lines = [line.split(None, 1) for line in _output(["ps", "-xo", "pid=,comm="]).splitlines()]
        return [
            int(p[0])
            for p in lines
            if len(p) == 2 and p[1].startswith(ours) and p[1].endswith("/Contents/MacOS/Discord")
        ]
    return list(_linux_pids(root))


def close(force=False):
    """Asks Discord to close and waits; StillOpen if it didn't. force ends it, which the window only does
    after asking."""
    for pid in running():
        if WINDOWS:
            _output(["taskkill", *(["/F"] if force else []), "/PID", str(pid)])
            continue
        try:
            os.kill(pid, signal.SIGKILL if force else signal.SIGTERM)
        except OSError:
            pass
    end = time.monotonic() + CLOSING
    while running():
        if time.monotonic() > end:
            raise StillOpen("Discord is still open. Quit it from its tray icon, then try again.")
        time.sleep(0.5)


# the download


def _in_words(output):
    """What went wrong, from what Discord's tool said."""
    said = "\n".join(output)
    if "wasn't expected" in said or "isn't valid" in said:
        return OLD_DISCORD
    if re.search(r"No space left|StorageFull|os error (28|112)\b", said):
        return "The disk is full. Phoenix needs about 2 GB while it installs."
    if re.search(r"Reqwest|dns error|Connect|timed? ?out", said):
        return "Discord's update server can't be reached. Check your internet connection."
    return "Discord's downloader stopped: " + (output[-1][:300] if output else "it didn't say why") + "."


def _environment():
    """Without the library folder of the bundled installer, which isn't for other programs."""
    env = dict(os.environ)
    if getattr(sys, "frozen", False):
        before = env.pop("LD_LIBRARY_PATH_ORIG", None)
        env.pop("LD_LIBRARY_PATH", None)
        if before:
            env["LD_LIBRARY_PATH"] = before
    return env


def _lines(process):
    """Its lines as they come, and None for each second without one. Ends when it does."""
    said = queue.Queue()

    def read():
        for line in process.stdout:
            said.put(line.strip())
        said.put(EOFError)

    threading.Thread(target=read, daemon=True).start()
    while True:
        try:
            line = said.get(timeout=1)
        except queue.Empty:
            line = None
        if line is EOFError:
            return
        yield line


def _show(line, step):
    m = re.search(r"downloaded (\d+)%, installed (\d+)%", line)
    if not m:
        return
    down, installed = int(m[1]), int(m[2])
    if down < 100:
        step(f"Discord is downloading Phoenix  ·  {down}%", down)
    else:
        step(f"Discord is installing Phoenix  ·  {installed}%", installed)


def download(log, step, cancelled):
    """Has Discord download Phoenix and returns the new folder's name. Raises Cancelled, or RuntimeError
    with what to tell the user."""
    program, root = tool(), discord_folder()
    if not program:
        raise RuntimeError(why_not())
    root.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(root).free < NEEDS_MB << 20:
        raise RuntimeError(f"There isn't enough free space on the disk with {root}. Phoenix needs about 2 GB.")
    cmd = [str(program), "--no-gui", "--distribution", "phoenix", str(root), "stable"]
    log("$ " + " ".join(cmd))
    step("Discord is looking for Phoenix")
    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        text=True,
        errors="replace",
        creationflags=NO_WINDOW,
        env=_environment(),
    )
    output, heard = [], time.monotonic()
    try:
        for line in _lines(process):
            if cancelled.is_set():
                raise Cancelled
            if line:
                heard = time.monotonic()
                output.append(line)
                log("  " + line)
                _show(line, step)
            elif time.monotonic() - heard > SILENCE:
                raise RuntimeError("Discord's downloader stopped answering. Check your internet connection.")
        code = process.wait()
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
    folder = output[-1] if output else ""
    if code == 0 and re.fullmatch(r"phoenix-[\d.]+", folder) and (root / folder).is_dir():
        return folder
    raise RuntimeError(_in_words(output))
