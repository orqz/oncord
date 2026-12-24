# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes the normal "Discord" entry open Discord with oncord, and undoes it.

    python3 core/launcher.py inject | uninject | status

Discord's program files are never changed; the originals of what is changed are kept in <oncord data>/launcher-backup
and launcher.json. Standard library only: the `oncord` script runs this with the system Python.
Only the entries of the Discord that oncord uses are changed (discord_installs.py).
"""

import base64
import hashlib
import json
import os
import plistlib
import shlex
import shutil
import subprocess
import sys
import urllib.parse
from pathlib import Path

import discord_installs
from discord_installs import STABLE

MARK = "oncord-launcher"  # marks the files we write
ROOT = Path(__file__).resolve().parent.parent
WINDOWS = sys.platform == "win32"
MAC = sys.platform == "darwin"


def data_dir():
    if WINDOWS:
        return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "oncord"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "oncord"


def manifest_path():
    return data_dir() / "launcher.json"


def backup_dir():
    return data_dir() / "launcher-backup"


def enabled():
    """Cheap, for the Settings switch."""
    return manifest_path().exists()


def load_manifest():
    try:
        return json.loads(manifest_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"files": []}


def save_manifest(entries, autostart=None, discord=STABLE):
    path = manifest_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    data = {"version": 1, "files": entries}
    if discord != STABLE:
        data["discord"] = discord.key
    if autostart:
        data["autostart"] = autostart  # Discord's own "open on startup" command
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    tmp.replace(path)


def _backup_name(path):
    digest = hashlib.sha1(str(path).encode()).hexdigest()[:8]
    return f"{digest}-{Path(path).name}"


def _new_backup(path):
    """A free name for a backup of path: uninject keeps one it didn't put back."""
    name = _backup_name(path)
    backup, n = backup_dir() / name, 2
    while backup.exists() or backup.is_symlink():
        backup, n = backup_dir() / f"{n}-{name}", n + 1
    return backup


# Linux


def _xdg_data():
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")


def _bin_dir():
    return Path(os.environ.get("XDG_BIN_HOME") or Path.home() / ".local/bin")


def _desktop_quote(arg):
    """Quote one Exec argument as the desktop entry spec asks."""
    arg = arg.replace("%", "%%")
    if not any(c in arg for c in " \t\n\"'\\><~|&;$*?#()`"):
        return arg
    out = "".join("\\" + c if c in '"`$\\' else c for c in arg)
    return f'"{out}"'.replace("\\", "\\\\")  # the string-value level escapes \ once more


def _original_icon(apps, name):
    dirs = [apps] + [
        Path(d) / "applications" for d in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    ]
    for d in dirs:
        try:
            for line in (d / name).read_text(encoding="utf-8").splitlines():
                icon = line[5:].strip() if line.startswith("Icon=") else ""
                # the logo an older oncord's entry named may be gone
                if icon and (not icon.startswith("/") or Path(icon).exists()):
                    return icon
        except OSError:
            continue
    return str(ROOT / "assets" / "icon-256.png")


def linux_files(discord=STABLE):
    """{path: (content, mode)} that inject writes on Linux."""
    apps = _xdg_data() / "applications"
    entry = f"{discord.command}.desktop"
    script = str(ROOT / "oncord")
    desktop = "\n".join(
        [
            "[Desktop Entry]",
            "Type=Application",
            f"Name={discord.label}",
            "GenericName=Internet Messenger",
            "Comment=Discord with oncord. Run 'oncord uninject' to get the normal Discord back",
            f"Exec={_desktop_quote(script)} --discord %u",
            f"Icon={_original_icon(apps, entry)}",
            "Terminal=false",
            "Categories=Network;InstantMessaging;",
            "MimeType=x-scheme-handler/discord;",
            f"StartupWMClass={discord.command}",
            f"X-{MARK}=true",
            "",
        ]
    )
    wrapper = "\n".join(
        [
            "#!/bin/sh",
            f"# {MARK}: opens Discord with oncord. `oncord uninject` removes this file.",
            f'exec {shlex.quote(script)} --discord "$@"',
            "",
        ]
    )
    return {apps / entry: (desktop, 0o644), _bin_dir() / discord.command: (wrapper, 0o755)}


def _is_ours_file(path):
    try:
        head = path.read_bytes()[:4096].decode(errors="replace").splitlines()
    except OSError:
        return False
    return f"X-{MARK}=true" in head or any(line.startswith(f"# {MARK}:") for line in head)


def _inject_linux(discord=STABLE):
    entries = {e["path"]: e for e in load_manifest()["files"]}
    done = []
    for path, (content, mode) in linux_files(discord).items():
        entry = entries.get(str(path), {"path": str(path), "backup": None})
        if path.exists() or path.is_symlink():
            if not _is_ours_file(path):
                # not ours, e.g. the user's own discord.desktop: keep a copy
                backup = _new_backup(path)
                backup.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, backup, follow_symlinks=False)
                entry["backup"] = str(backup)
            if path.is_symlink():
                path.unlink()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".oncord-tmp")
        tmp.write_text(content)
        tmp.chmod(mode)
        tmp.replace(path)
        done.append(entry)
    save_manifest(done, discord=discord)
    return [f"{e['path']}" + (" (the old one is kept in launcher-backup)" if e["backup"] else "") for e in done]


def _uninject_linux():
    notes = []
    for e in load_manifest()["files"]:
        path = Path(e["path"])
        backup = Path(e["backup"]) if e.get("backup") else None
        if path.exists() or path.is_symlink():
            if not _is_ours_file(path):
                note = f"{path}: changed since, left as it is"
                notes.append(f"{note}. The one from before oncord is {backup}" if backup else note)
                continue
            path.unlink()
        if backup and (backup.exists() or backup.is_symlink()):
            os.replace(backup, path)
            notes.append(f"{path}: put back")
        else:
            notes.append(f"{path}: removed")
    return notes


def _status_linux():
    if not enabled():
        return "not injected", []
    files = [Path(e["path"]) for e in load_manifest()["files"]]
    missing = [str(p) for p in files if not _is_ours_file(p)]
    if missing or not files:
        return "broken (run 'oncord inject' to repair)", missing
    return "injected", [str(p) for p in files]


# Windows


class PowerShellLinks:
    """Reads and writes .lnk shortcuts through WScript.Shell (no pywin32)."""

    _READ = (
        "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:ONCORD_LNK);"
        "$j=ConvertTo-Json @{target=$s.TargetPath;args=$s.Arguments;"
        "icon=$s.IconLocation;workdir=$s.WorkingDirectory};"
        # ü as \u00fc: PowerShell prints in the console's code page, Python reads in another one
        r"[regex]::Replace($j,'[^\x00-\x7f]',{param($c) '\u{0:x4}' -f [int][char]$c.Value})"
    )
    _WRITE = (
        "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:ONCORD_LNK);"
        "$s.TargetPath=$env:ONCORD_TARGET;$s.Arguments=$env:ONCORD_ARGS;"
        "$s.IconLocation=$env:ONCORD_ICON;$s.WorkingDirectory=$env:ONCORD_WORKDIR;"
        "$s.Description='Discord with oncord';$s.WindowStyle=7;$s.Save()"
    )

    def _run(self, script, env):
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        return subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            env=dict(os.environ, **env),
            capture_output=True,
            text=True,
            creationflags=flags,
            check=True,
        ).stdout

    def read(self, path):
        return json.loads(self._run(self._READ, {"ONCORD_LNK": str(path)}))

    def write(self, path, target, args, icon, workdir):
        self._run(
            self._WRITE,
            {
                "ONCORD_LNK": str(path),
                "ONCORD_TARGET": target,
                "ONCORD_ARGS": args,
                "ONCORD_ICON": icon,
                "ONCORD_WORKDIR": workdir,
            },
        )


LINKS = PowerShellLinks()


class RunKey:
    """Discord's "Open Discord on startup": a value under
    HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run."""

    KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

    def read(self, name="Discord"):
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.KEY) as k:
                return winreg.QueryValueEx(k, name)[0]
        except OSError:
            return None

    def write(self, value, name="Discord"):
        import winreg

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, self.KEY) as k:
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, value)


RUN = RunKey()


def _is_ours_run(value):
    return "oncord.exe" in (value or "").lower()


def oncord_exe():
    if getattr(sys, "frozen", False):
        here = Path(sys.executable).resolve().parent
        return (here.parent if here.name == "proxy" else here) / "oncord.exe"  # the proxy runs from proxy\
    return ROOT / "oncord.exe"


def shortcut_dirs():
    appdata = Path(os.environ.get("APPDATA", Path.home()))
    profile = Path(os.environ.get("USERPROFILE", Path.home()))
    return [
        appdata / "Microsoft/Windows/Start Menu/Programs",
        profile / "Desktop",
        profile / "OneDrive/Desktop",
        appdata / "Microsoft/Internet Explorer/Quick Launch/User Pinned/TaskBar",
        appdata / "Microsoft/Internet Explorer/Quick Launch",
    ]


def _is_ours_link(info):
    return Path(info.get("target") or "").name.lower() == "oncord.exe"


def _is_discord_link(info, discord=STABLE):
    target = (info.get("target") or "").lower().replace("/", "\\")
    root = str(discord_installs.folder(discord)).lower().replace("/", "\\")
    return target.startswith(root + "\\")  # with the \: DiscordCanary is another Discord


def find_shortcuts(links=None, discord=STABLE):
    """Discord.lnk files (Discord Canary.lnk ...) in the Start menu (any subfolder), desktop and taskbar."""
    links = links or LINKS
    name = f"{discord.label}.lnk"
    found = []
    seen = set()
    for d in shortcut_dirs():
        if not d.is_dir():
            continue
        pattern = f"**/{name}" if d.name == "Programs" else name
        for p in d.glob(pattern):
            if str(p).lower() in seen:
                continue
            seen.add(str(p).lower())
            try:
                info = links.read(p)
            except Exception:
                continue
            if _is_ours_link(info) or _is_discord_link(info, discord):
                found.append((p, info))
    return found


def _inject_windows(links=None, discord=STABLE):
    links = links or LINKS
    exe = oncord_exe()
    entries = {e["path"].lower(): e for e in load_manifest()["files"]}
    done, notes = [], []
    for path, info in find_shortcuts(links, discord):
        entry = entries.pop(str(path).lower(), {"path": str(path), "backup": None})
        if not _is_ours_link(info):
            backup = backup_dir() / _backup_name(path)
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, backup)
            entry["backup"] = str(backup)
            entry["icon"] = info.get("icon") or ""
            notes.append(str(path))
        icon = entry.get("icon") or ""
        if not icon or icon.startswith(","):
            ico = discord_installs.folder(discord) / "app.ico"  # the icon of Discord's own shortcuts
            icon = f"{ico},0" if ico.exists() else f"{exe},0"
        links.write(path, str(exe), "", icon, str(exe.parent))
        done.append(entry)
    # taken over earlier, removed by Discord since
    for e in entries.values():
        if e.get("backup"):
            Path(e["backup"]).unlink(missing_ok=True)
    # Turning it off in Discord deletes the value. Turned on again, Discord writes its own, which the next
    # start takes over.
    autostart = load_manifest().get("autostart")
    run = RUN.read(discord.program)
    if run and not _is_ours_run(run):
        autostart = run
        RUN.write(f'"{exe}" --start-inactive', discord.program)
        notes.append("Open Discord on startup")
    save_manifest(done, autostart, discord)
    return (
        notes
        or [e["path"] for e in done]
        or [f"no {discord.label} shortcuts found; oncord.exe will look again each start"]
    )


def _uninject_windows(links=None, discord=STABLE):
    links = links or LINKS
    notes = []
    for e in load_manifest()["files"]:
        path = Path(e["path"])
        backup = Path(e["backup"]) if e.get("backup") else None
        try:
            ours = path.exists() and _is_ours_link(links.read(path))
        except Exception:
            ours = False
        if backup and backup.exists():
            if ours or not path.exists():
                os.replace(backup, path)
                notes.append(f"{path}: put back")
            else:
                backup.unlink()  # Discord made a new one since: keep that
                notes.append(f"{path}: Discord replaced it already")
        elif ours:
            path.unlink()
            notes.append(f"{path}: removed")
    original = load_manifest().get("autostart")
    if _is_ours_run(RUN.read(discord.program)) and original:
        RUN.write(original, discord.program)
        notes.append("Open Discord on startup: put back")
    return notes


# macOS


class DefaultsDock:
    """Reads and writes the Dock's settings (com.apple.dock) with `defaults`."""

    def read(self):
        out = subprocess.run(["defaults", "export", "com.apple.dock", "-"], capture_output=True, check=True).stdout
        return plistlib.loads(out)

    def write(self, data):
        subprocess.run(["defaults", "import", "com.apple.dock", "-"], input=plistlib.dumps(data), check=True)
        subprocess.run(["killall", "Dock"], check=False)  # it restarts with the new settings


DOCK = DefaultsDock()


def oncord_app():
    return Path.home() / "Applications" / "oncord.app"


def _tile_url(tile):
    return ((tile.get("tile-data") or {}).get("file-data") or {}).get("_CFURLString", "")


def _is_discord_tile(tile, discord=STABLE):
    url = urllib.parse.unquote(_tile_url(tile)).rstrip("/")
    return url.endswith(f"/{discord.label}.app") and "/oncord/" not in url


def _is_ours_tile(tile):
    return _tile_url(tile).rstrip("/").endswith("/oncord.app")


def _inject_mac(dock=None, discord=STABLE):
    dock = dock or DOCK
    if not oncord_app().exists():
        raise RuntimeError(f"{oncord_app()} is missing: run install.sh first")
    data = dock.read()
    apps = data.get("persistent-apps", [])
    old = load_manifest()["files"]
    entries = [e for e in old if any(_is_ours_tile(t) for t in apps)]
    changed = False
    for i, tile in enumerate(apps):
        if not _is_discord_tile(tile, discord):
            continue
        original = base64.b64encode(plistlib.dumps(tile)).decode()
        ours = dict(tile)
        td = dict(tile.get("tile-data") or {})
        td.pop("book", None)  # a bookmark to Discord.app would win over the URL
        td["file-data"] = {"_CFURLString": oncord_app().as_uri() + "/", "_CFURLStringType": 15}
        td["bundle-identifier"] = "dev.oncord.launcher"
        ours["tile-data"] = td
        apps[i] = ours
        entries.append({"path": f"dock:{i}", "backup": None, "tile": original})
        changed = True
    if changed:
        dock.write(data)
    save_manifest(entries, discord=discord)
    if entries:
        return [f"Dock: the {discord.label} icon now opens oncord"]
    return [
        f"{discord.label} isn't in your Dock: open oncord from Launchpad or Spotlight "
        "(or drag ~/Applications/oncord.app to the Dock)"
    ]


def _uninject_mac(dock=None):
    dock = dock or DOCK
    saved = [e["tile"] for e in load_manifest()["files"] if e.get("tile")]
    if not saved:
        return ["Dock: nothing to put back"]
    data = dock.read()
    apps = data.get("persistent-apps", [])
    notes = []
    for i, tile in enumerate(apps):
        if _is_ours_tile(tile) and saved:
            apps[i] = plistlib.loads(base64.b64decode(saved.pop(0)))
            notes.append("Dock: Discord's icon put back")
    if notes:
        dock.write(data)
    return notes or ["Dock: oncord's icon was removed meanwhile, nothing to put back"]


# every system


def _chosen():
    """Note that the user made a choice, so install.sh keeps it."""
    data_dir().mkdir(parents=True, exist_ok=True)
    (data_dir() / "launcher-chosen").touch()


def inject(again=False):
    """again: the user asks for it, so look at every Discord, not only those discord_installs.used() allows."""
    _chosen()
    before = discord_installs.recorded(manifest_path())
    discord = discord_installs.used(None if again else before) or before or STABLE
    if discord not in discord_installs.allowed():  # an oncord that used Canary was here
        _put_back(discord)
        return []
    if before and discord != before:
        _put_back(before)
    return (_inject_windows if WINDOWS else _inject_mac if MAC else _inject_linux)(discord=discord)


def uninject():
    _chosen()
    before = discord_installs.recorded(manifest_path())
    return _put_back(before) if before else ["not injected, nothing to undo"]


def _put_back(discord):
    notes = _uninject_windows(discord=discord) if WINDOWS else _uninject_mac() if MAC else _uninject_linux()
    manifest_path().unlink(missing_ok=True)
    try:
        backup_dir().rmdir()
    except OSError:
        pass
    return notes


def status():
    if WINDOWS or MAC:
        if not enabled():
            return "not injected", []
        return "injected", [e["path"] for e in load_manifest()["files"]]
    return _status_linux()


def refresh():
    """Take over shortcuts Discord's updater made again. oncord.exe calls this on each start."""
    if enabled():
        try:
            inject()
        except Exception:  # Discord should still open; the next start tries again
            pass


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "status"
    if cmd in ("inject", "repair"):
        for line in inject(again=True):
            print("oncord: now opens oncord:", line)
        if discord_installs.only_canary():
            print(discord_installs.NO_CANARY)
        else:
            print("oncord: starting Discord now opens it with oncord. Undo with 'oncord uninject'.")
    elif cmd == "follow":  # the launchers, when another Discord has Phoenix now or Canary was used
        inject()
    elif cmd == "uninject":
        for line in uninject():
            print("oncord:", line)
        print("oncord: Discord opens normally again. 'oncord inject' turns it back on.")
    elif cmd == "status":
        state, files = status()
        print("oncord:", state)
        for f in files:
            print("   ", f)
    else:
        print("usage: oncord inject | uninject | status", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
