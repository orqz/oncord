# SPDX-License-Identifier: GPL-3.0-or-later
"""python3 core/launcher.py inject | uninject | status: makes the normal "Discord" entry open Discord with oncord.
Discord's program files are never changed, the originals of the rest are in <oncord data>/launcher-backup. Standard
library only: the `oncord` script runs this with the system Python."""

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

MARK = "oncord-launcher"
ROOT = Path(__file__).resolve().parent.parent
WINDOWS = sys.platform == "win32"
MAC = sys.platform == "darwin"


def _xdg_data():
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")


def data_dir():
    if WINDOWS:
        return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "oncord"
    return _xdg_data() / "oncord"


def manifest_path():
    return data_dir() / "launcher.json"


def backup_dir():
    return data_dir() / "launcher-backup"


def enabled():
    return manifest_path().exists()


def load_manifest():
    try:
        return json.loads(manifest_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"files": []}


def save_manifest(entries, autostart=None, discord=STABLE):
    path = manifest_path()
    tmp = path.with_suffix(".json.tmp")
    data = {"version": 1, "files": entries}
    if discord != STABLE:
        data["discord"] = discord.key
    if autostart:
        data["autostart"] = autostart  # Discord's own "open on startup" command
    if path.exists() and data == load_manifest():  # nothing changed, as at most starts
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    tmp.replace(path)


def _backup_name(path):
    digest = hashlib.sha1(str(path).encode()).hexdigest()[:8]
    return f"{digest}-{Path(path).name}"


def _new_backup(path):
    """uninject keeps one it didn't put back, so the name has to be free."""
    name = _backup_name(path)
    backup, n = backup_dir() / name, 2
    while backup.exists() or backup.is_symlink():
        backup, n = backup_dir() / f"{n}-{name}", n + 1
    return backup


def _bin_dir():
    return Path(os.environ.get("XDG_BIN_HOME") or Path.home() / ".local/bin")


def _desktop_quote(arg):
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
    """{path: (content, mode)}"""
    apps = _xdg_data() / "applications"
    entry = f"{discord.command}.desktop"
    script = str(ROOT / "oncord")
    wrapper_path = _bin_dir() / discord.command
    run, start = f"{_desktop_quote(script)} --discord", f'exec {shlex.quote(script)} --discord "$@"'
    if _in_chosen_folder():
        run = _desktop_quote(str(wrapper_path))
        start = _WITHOUT.format(script=shlex.quote(script), command=discord.command, data=discord.data, mark=MARK)
    desktop = "\n".join(
        [
            "[Desktop Entry]",
            "Type=Application",
            f"Name={discord.label}",
            "GenericName=Internet Messenger",
            "Comment=Discord with oncord. Run 'oncord uninject' to get the normal Discord back",
            f"Exec={run} %u",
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
            start,
            "",
        ]
    )
    return {apps / entry: (desktop, 0o644), wrapper_path: (wrapper, 0o755)}


# The disk of a folder the user chose can be missing, which must not keep anyone from Discord.
_WITHOUT = """\
if [ -x {script} ]; then exec {script} --discord "$@"; fi
tell() {{
    echo "oncord: $1" >&2
    if command -v notify-send >/dev/null; then notify-send -a oncord oncord "$1" >/dev/null 2>&1; fi
}}
IFS=:
for folder in $PATH /usr/bin; do
    if [ -x "$folder/{command}" ] && ! grep -q '^# {mark}:' "$folder/{command}"; then
        tell "oncord's folder isn't there, so Discord opens without it."
        exec "$folder/{command}" "$@"
    fi
done
phoenix=$(ls -d "$HOME/.config/{data}"/phoenix-*/bin/discord-phoenix 2>/dev/null | sort -rV | head -n 1)
if [ -x "$phoenix" ]; then
    tell "oncord's folder isn't there, so Discord opens without it."
    for arg in "$@"; do   # Phoenix only takes a link
        shift
        case $arg in discord:*) set -- "$@" "$arg" ;; esac
    done
    exec "$phoenix" "$@"
fi
tell "oncord's folder isn't there, and no other Discord was found. Connect its disk, or run the oncord installer."
exit 1"""


def _in_chosen_folder():
    """As core/install_folder.py's chosen(), which can't be imported here."""
    try:
        recorded = (data_dir() / "install-folder").read_text(encoding="utf-8").rstrip("\n")
    except (OSError, ValueError):
        recorded = ""
    return (ROOT / ".oncord-files").exists() or recorded == str(ROOT)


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
                # the user's own discord.desktop, for example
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
    return [e["path"] + (" (the old one is kept in launcher-backup)" if e["backup"] else "") for e in done]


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


class ShellLinks:
    """.lnk shortcuts."""

    def read(self, path):
        import windows_shortcuts

        return windows_shortcuts.read(path)

    def write(self, path, target, args, icon, workdir):
        import windows_shortcuts

        windows_shortcuts.write(path, target, args, icon, workdir)


LINKS = ShellLinks()


class RunKey:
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
        return Path(sys.executable).resolve().parent / "oncord.exe"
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
    """In the Start menu (any subfolder), desktop and taskbar."""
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
        ours = {"target": str(exe), "args": "", "icon": icon, "workdir": str(exe.parent)}
        if any((info.get(key) or "").lower() != value.lower() for key, value in ours.items()):
            links.write(path, **ours)
        done.append(entry)
    # taken over earlier, removed by Discord since
    for e in entries.values():
        if e.get("backup"):
            Path(e["backup"]).unlink(missing_ok=True)
    # Turning it off in Discord deletes the value. Turned on again, Discord writes its own.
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


class DefaultsDock:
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


def _chosen():
    """So install.sh keeps the user's choice."""
    if not (data_dir() / "launcher-chosen").exists():
        data_dir().mkdir(parents=True, exist_ok=True)
        (data_dir() / "launcher-chosen").touch()


def inject(again=False):
    """again: look at every Discord, not only those discord_installs.used() allows."""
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
    """For shortcuts Discord's updater made again. oncord.exe calls this on each start."""
    if enabled():
        try:
            inject()
        except Exception:  # Discord should still open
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
    elif cmd == "follow":  # another Discord has Phoenix now, or Canary was used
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
    elif cmd == "quote":  # for install.sh
        print(_desktop_quote(argv[2]))
    else:
        print("usage: oncord inject | uninject | status", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
