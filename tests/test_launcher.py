# SPDX-License-Identifier: GPL-3.0-or-later
"""oncord inject / uninject, all in temporary folders."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "core"))
from helpers import remove, remove_tree, temp_home

import launcher


def test_launcher():
    USER_DESKTOP = """[Desktop Entry]
Name=Discord
Exec=/usr/bin/discord --ozone-platform-hint=auto --url -- %u
Icon=discord
Type=Application
MimeType=x-scheme-handler/discord;
"""

    def fresh_home():
        home = temp_home("oncord-lt-")
        system = home / "usr/share"
        (system / "applications").mkdir(parents=True)
        (system / "applications/discord.desktop").write_text(USER_DESKTOP.replace("--ozone-platform-hint=auto ", ""))
        os.environ["USERPROFILE"] = str(home)  # Path.home() on Windows
        return home

    # .desktop files, a bash script and Unix modes
    launcher.WINDOWS, launcher.MAC = False, False
    if sys.platform.startswith("linux"):
        home = fresh_home()
        apps = home / ".local/share/applications"
        apps.mkdir(parents=True)
        (apps / "discord.desktop").write_text(USER_DESKTOP)
        (apps / "discord.desktop").chmod(0o600)
        assert launcher.status()[0] == "not injected" and not launcher.enabled()

        launcher.inject()
        desktop = (apps / "discord.desktop").read_text(encoding="utf-8")
        wrapper = home / ".local/bin/discord"
        assert "X-oncord-launcher=true" in desktop and "Name=Discord" in desktop
        assert f"Exec={REPO / 'oncord'} --discord %u" in desktop or f'Exec="{REPO / "oncord"}" --discord %u' in desktop
        assert "Icon=discord" in desktop and "MimeType=x-scheme-handler/discord;" in desktop
        assert os.access(wrapper, os.X_OK) and "--discord" in wrapper.read_text(encoding="utf-8")
        assert launcher.enabled() and launcher.status()[0] == "injected"
        backups = list(launcher.backup_dir().iterdir())
        assert len(backups) == 1 and backups[0].read_text(encoding="utf-8") == USER_DESKTOP
        if shutil.which("desktop-file-validate"):
            r = subprocess.run(["desktop-file-validate", str(apps / "discord.desktop")], capture_output=True, text=True)
            assert r.returncode == 0 and "error" not in r.stdout.lower(), r.stdout

        # inject again = repair: the backup must still be the user's file
        remove(apps / "discord.desktop")
        assert launcher.status()[0].startswith("broken")
        launcher.inject()
        assert launcher.status()[0] == "injected"
        assert list(launcher.backup_dir().iterdir())[0].read_text(encoding="utf-8") == USER_DESKTOP

        launcher.uninject()
        assert (apps / "discord.desktop").read_text(encoding="utf-8") == USER_DESKTOP
        assert (apps / "discord.desktop").stat().st_mode & 0o777 == 0o600
        assert not wrapper.exists() and not launcher.manifest_path().exists()
        assert not launcher.backup_dir().exists()
        assert launcher.status()[0] == "not injected"
        assert launcher.uninject() == ["not injected, nothing to undo"]

        home = fresh_home()
        launcher.inject()
        apps = home / ".local/share/applications"
        assert "Icon=discord" in (apps / "discord.desktop").read_text(encoding="utf-8")
        gone = desktop.replace("Icon=discord", "Icon=/gone/plug-256.png")
        (apps / "discord.desktop").write_text(gone, encoding="utf-8")
        assert launcher._original_icon(apps, "discord.desktop") == "discord", (
            "an icon file that no longer exists isn't kept"
        )
        (apps / "discord.desktop").write_text(desktop, encoding="utf-8")
        launcher.uninject()
        assert not (apps / "discord.desktop").exists() and not (home / ".local/bin/discord").exists()

        home = fresh_home()
        launcher.inject()
        apps = home / ".local/share/applications"
        (apps / "discord.desktop").write_text(USER_DESKTOP)
        notes = launcher.uninject()
        assert (apps / "discord.desktop").read_text(encoding="utf-8") == USER_DESKTOP
        assert any("left as it is" in n for n in notes)

        home = fresh_home()
        entry = home / ".local/share/applications/discord.desktop"
        entry.parent.mkdir(parents=True, exist_ok=True)
        entry.write_text(USER_DESKTOP)
        launcher.inject()
        entry.write_text("[Desktop Entry]\nName=Newer\n")
        notes = launcher.uninject()
        kept = next(launcher.backup_dir().iterdir())
        assert any(str(kept) in n for n in notes), notes
        launcher.inject()
        launcher.uninject()
        assert entry.read_text(encoding="utf-8") == "[Desktop Entry]\nName=Newer\n"
        assert kept.read_text(encoding="utf-8") == USER_DESKTOP and len(list(launcher.backup_dir().iterdir())) == 1

        assert launcher._desktop_quote("/home/a b/oncord") == '"/home/a b/oncord"'
        assert launcher._desktop_quote("/x/100%") == "/x/100%%"

        home = fresh_home()
        env = dict(os.environ, ONCORD_PHOENIX=str(home / "no-phoenix"))
        for k in ("DISPLAY", "WAYLAND_DISPLAY"):  # nothing started here may open a window
            env.pop(k, None)
        fake_bin = home / "usr/bin"
        fake_bin.mkdir(parents=True)
        (fake_bin / "discord").write_text(f'#!/bin/sh\necho "normal discord: $*" > {home}/ran\n')
        (fake_bin / "discord").chmod(0o755)
        env["PATH"] = f"{home}/.local/bin:{fake_bin}:/usr/bin:/bin"
        out = subprocess.run(
            [str(REPO / "oncord"), "inject"], env=env, capture_output=True, text=True, check=True
        ).stdout
        assert "Undo with 'oncord uninject'" in out
        assert (
            "injected"
            in subprocess.run(
                [str(REPO / "oncord"), "status"], env=env, capture_output=True, text=True, check=True
            ).stdout
        )
        found = subprocess.run(["bash", "-c", "type -ap discord"], env=env, capture_output=True, text=True).stdout
        assert found.splitlines()[:2] == [str(home / ".local/bin/discord"), str(fake_bin / "discord")], found
        subprocess.run(["discord", "--url", "--", "discord://-/channels/@me"], env=env, check=True, timeout=30)
        assert (home / "ran").read_text(encoding="utf-8") == "normal discord: --url -- discord://-/channels/@me\n"
        subprocess.run([str(REPO / "oncord"), "uninject"], env=env, check=True, capture_output=True)
        assert not (home / ".local/bin/discord").exists()

    # Windows: shortcuts are fake .lnk files holding JSON; the real ones go through core/windows_shortcuts.py

    class FakeLinks:
        def read(self, path):
            return json.loads(Path(path).read_text(encoding="utf-8"))

        writes = 0

        def write(self, path, target, args, icon, workdir):
            self.writes += 1
            Path(path).write_text(json.dumps({"target": target, "args": args, "icon": icon, "workdir": workdir}))

    class FakeRun:
        value = None

        def read(self, name):
            assert name == "Discord"
            return self.value

        def write(self, value, name):
            assert name == "Discord"
            self.value = value

    launcher.WINDOWS = launcher.discord_installs.WINDOWS = True
    launcher.LINKS = FakeLinks()
    launcher.RUN = FakeRun()
    discord_run = '"C:\\Discord\\Discord.exe" --processStart Discord.exe --process-start-args "--start-inactive"'
    launcher.RUN.value = discord_run
    win = Path(tempfile.mkdtemp(prefix="oncord-lt-win-"))
    os.environ.update(LOCALAPPDATA=str(win / "Local"), APPDATA=str(win / "Roaming"), USERPROFILE=str(win / "me"))
    update = str(win / "Local/Discord/Update.exe")
    start = win / "Roaming/Microsoft/Windows/Start Menu/Programs/Discord Inc/Discord.lnk"
    desk = win / "me/Desktop/Discord.lnk"
    other = win / "me/Desktop/Other/Discord.lnk"
    for p in (start, desk, other):
        p.parent.mkdir(parents=True, exist_ok=True)
    original = json.dumps(
        {
            "target": update,
            "args": "--processStart Discord.exe",
            "icon": str(win / "Local/Discord/app.ico") + ",0",
            "workdir": "",
        }
    )
    start.write_text(original)
    desk.write_text(original)
    other.write_text(json.dumps({"target": "C:/Games/thing.exe", "args": "", "icon": "", "workdir": ""}))

    launcher.inject()
    for p in (start, desk):
        info = json.loads(p.read_text(encoding="utf-8"))
        assert Path(info["target"]).name == "oncord.exe" and info["args"] == ""
        assert info["icon"].endswith("app.ico,0")
    assert "thing.exe" in other.read_text(encoding="utf-8")
    assert launcher.status()[0] == "injected" and len(launcher.status()[1]) == 2

    # Discord's updater puts its desktop shortcut back
    desk.write_text(original)
    launcher.refresh()
    assert Path(json.loads(desk.read_text(encoding="utf-8"))["target"]).name == "oncord.exe"
    assert len(list(launcher.backup_dir().iterdir())) == 2

    assert launcher.RUN.value.endswith('oncord.exe" --start-inactive'), launcher.RUN.value
    assert launcher.load_manifest()["autostart"] == discord_run
    launcher.refresh()
    assert launcher.load_manifest()["autostart"] == discord_run
    # a start at which nothing has changed writes nothing
    files = [start, desk, launcher.manifest_path(), launcher.data_dir() / "launcher-chosen"]
    for f in files:
        os.utime(f, (1, 1))
    writes = launcher.LINKS.writes
    launcher.refresh()
    assert launcher.LINKS.writes == writes and {f.stat().st_mtime for f in files} == {1}

    launcher.uninject()
    assert start.read_text(encoding="utf-8") == original and desk.read_text(encoding="utf-8") == original
    assert launcher.RUN.value == discord_run
    assert not launcher.manifest_path().exists() and not launcher.backup_dir().exists()

    # Discord rewrote its auto-start (setting toggled)
    launcher.inject()
    launcher.RUN.value = discord_run
    launcher.refresh()
    assert "oncord.exe" in launcher.RUN.value
    launcher.RUN.value = None
    launcher.uninject()
    assert launcher.RUN.value is None
    launcher.RUN.value = None

    launcher.inject()
    fresh = original.replace("--processStart", "--processStart  ")
    start.write_text(fresh)
    launcher.uninject()
    assert start.read_text(encoding="utf-8") == fresh and desk.read_text(encoding="utf-8") == original

    # oncord.exe looks again each start
    remove_tree(win / "me/Desktop")
    remove(start)
    notes = launcher.inject()
    assert launcher.enabled() and "no Discord shortcuts" in notes[0]
    launcher.uninject()

    if sys.platform == "win32":  # a real shortcut, of somebody with a ü in their name
        links, lnk, target = launcher.ShellLinks(), win / "Discord.lnk", r"C:\Users\Jürgen\Discord\Update.exe"
        links.write(lnk, target, "--processStart Discord.exe", target + ",0", "C:\\")
        made = {
            "target": target,
            "args": "--processStart Discord.exe",
            "icon": target + ",0",
            "workdir": "C:\\",
        }
        assert links.read(lnk) == made, links.read(lnk)
        links.write(lnk, r"C:\o\oncord.exe", "", r"C:\o\app.ico,2", r"C:\o")  # over the one that is there
        assert links.read(lnk)["target"] == r"C:\o\oncord.exe" and links.read(lnk)["args"] == "", links.read(lnk)
        assert links.read(lnk)["icon"] == r"C:\o\app.ico,2", links.read(lnk)
        try:
            links.read(win / "none.lnk")
        except OSError:
            pass
        else:
            raise AssertionError("no such shortcut")

    # macOS: the Dock's settings as a plist in memory
    import plistlib

    class FakeDock:
        def __init__(self, data):
            self.data = plistlib.dumps(data)
            self.writes = 0

        def read(self):
            return plistlib.loads(self.data)

        def write(self, data):
            self.data = plistlib.dumps(data)
            self.writes += 1

    launcher.WINDOWS, launcher.MAC = False, True
    launcher.discord_installs.WINDOWS, launcher.discord_installs.MAC = False, True
    home = fresh_home()
    (home / "Applications/oncord.app").mkdir(parents=True)
    discord_tile = {
        "GUID": 42,
        "tile-type": "file-tile",
        "tile-data": {
            "file-label": "Discord",
            "bundle-identifier": "com.hnc.Discord",
            "book": b"bookmark-bytes",
            "file-data": {"_CFURLString": "file:///Applications/Discord.app/", "_CFURLStringType": 15},
        },
    }
    safari = {"GUID": 1, "tile-data": {"file-data": {"_CFURLString": "file:///Applications/Safari.app/"}}}
    dock = FakeDock({"persistent-apps": [safari, discord_tile], "tilesize": 48})
    before = dock.data
    launcher.DOCK = dock
    notes = launcher.inject()
    apps = dock.read()["persistent-apps"]
    assert "now opens oncord" in notes[0] and dock.writes == 1
    assert apps[0] == safari and apps[1]["tile-data"]["file-data"]["_CFURLString"].endswith("/Applications/oncord.app/")
    assert "book" not in apps[1]["tile-data"] and apps[1]["GUID"] == 42
    launcher.inject()
    assert len(launcher.load_manifest()["files"]) == 1
    launcher.uninject()
    assert dock.data == before
    launcher.DOCK = FakeDock({"persistent-apps": [safari]})
    assert "Launchpad" in launcher.inject()[0]
    launcher.uninject()
    launcher.MAC = launcher.discord_installs.MAC = False

    print("launcher tests passed")


if __name__ == "__main__":
    test_launcher()
