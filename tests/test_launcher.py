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
        home = temp_home("oncord-lt-")  # XDG_DATA_DIRS: ~/usr/share
        system = home / "usr/share"
        (system / "applications").mkdir(parents=True)
        (system / "applications/discord.desktop").write_text(USER_DESKTOP.replace("--ozone-platform-hint=auto ", ""))
        os.environ["USERPROFILE"] = str(home)  # Path.home() on Windows
        return home

    # Linux: .desktop files, a bash script and Unix modes, so it runs on Linux only
    launcher.WINDOWS, launcher.MAC = False, False
    if sys.platform.startswith("linux"):
        # the user has their own discord.desktop (like the Wayland flags one)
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

        # inject again = repair: the backup must still be the user's file, not ours
        remove(apps / "discord.desktop")  # something deleted it
        assert launcher.status()[0].startswith("broken")
        launcher.inject()
        assert launcher.status()[0] == "injected"
        assert list(launcher.backup_dir().iterdir())[0].read_text(encoding="utf-8") == USER_DESKTOP

        launcher.uninject()
        assert (apps / "discord.desktop").read_text(encoding="utf-8") == USER_DESKTOP  # byte for byte
        assert (apps / "discord.desktop").stat().st_mode & 0o777 == 0o600
        assert not wrapper.exists() and not launcher.manifest_path().exists()
        assert not launcher.backup_dir().exists()
        assert launcher.status()[0] == "not injected"
        assert launcher.uninject() == ["not injected, nothing to undo"]

        # no user file: uninject leaves nothing behind; Icon comes from the system entry
        home = fresh_home()
        launcher.inject()
        apps = home / ".local/share/applications"
        assert "Icon=discord" in (apps / "discord.desktop").read_text(encoding="utf-8")
        gone = desktop.replace("Icon=discord", "Icon=/gone/plug-256.png")  # an older oncord's logo
        (apps / "discord.desktop").write_text(gone, encoding="utf-8")
        assert launcher._original_icon(apps, "discord.desktop") == "discord", (
            "an icon file that no longer exists isn't kept"
        )
        (apps / "discord.desktop").write_text(desktop, encoding="utf-8")
        launcher.uninject()
        assert not (apps / "discord.desktop").exists() and not (home / ".local/bin/discord").exists()

        # the user replaced our file meanwhile: uninject leaves theirs alone
        home = fresh_home()
        launcher.inject()
        apps = home / ".local/share/applications"
        (apps / "discord.desktop").write_text(USER_DESKTOP)
        notes = launcher.uninject()
        assert (apps / "discord.desktop").read_text(encoding="utf-8") == USER_DESKTOP
        assert any("left as it is" in n for n in notes)

        # and the entry from before oncord is kept and named, also after another round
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

        # a path with spaces is quoted for the Exec line
        assert launcher._desktop_quote("/home/a b/oncord") == '"/home/a b/oncord"'
        assert launcher._desktop_quote("/x/100%") == "/x/100%%"

        # the oncord script: `oncord inject` / `status` / `uninject`, and `--discord` without Phoenix opens
        # the normal Discord (skipping our own wrapper)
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

    # Windows: shortcuts are fake .lnk files holding JSON; the real ones go through PowerShell

    class FakeLinks:
        def read(self, path):
            return json.loads(Path(path).read_text(encoding="utf-8"))

        def write(self, path, target, args, icon, workdir):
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
    other = win / "me/Desktop/Other/Discord.lnk"  # not a Discord shortcut folder: ignored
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
        assert info["icon"].endswith("app.ico,0")  # still looks like Discord
    assert "thing.exe" in other.read_text(encoding="utf-8")
    assert launcher.status()[0] == "injected" and len(launcher.status()[1]) == 2

    # Discord's updater puts its desktop shortcut back: refresh takes it over again
    desk.write_text(original)
    launcher.refresh()
    assert Path(json.loads(desk.read_text(encoding="utf-8"))["target"]).name == "oncord.exe"
    assert len(list(launcher.backup_dir().iterdir())) == 2

    # auto-start at login opens oncord, and the original is kept
    assert launcher.RUN.value.endswith('oncord.exe" --start-inactive'), launcher.RUN.value
    assert launcher.load_manifest()["autostart"] == discord_run
    launcher.refresh()  # a second inject keeps the original
    assert launcher.load_manifest()["autostart"] == discord_run

    launcher.uninject()
    assert start.read_text(encoding="utf-8") == original and desk.read_text(encoding="utf-8") == original
    assert launcher.RUN.value == discord_run  # auto-start put back
    assert not launcher.manifest_path().exists() and not launcher.backup_dir().exists()

    # Discord rewrote its auto-start (setting toggled): the next start takes it over again
    launcher.inject()
    launcher.RUN.value = discord_run
    launcher.refresh()
    assert "oncord.exe" in launcher.RUN.value
    # turned off in Discord while oncord was on: uninject doesn't turn it back on
    launcher.RUN.value = None
    launcher.uninject()
    assert launcher.RUN.value is None
    launcher.RUN.value = None

    # Discord replaced a taken-over shortcut with its own: uninject keeps Discord's
    launcher.inject()
    fresh = original.replace("--processStart", "--processStart  ")
    start.write_text(fresh)
    launcher.uninject()
    assert start.read_text(encoding="utf-8") == fresh and desk.read_text(encoding="utf-8") == original

    # no Discord shortcuts yet: inject still turns it on (oncord.exe looks again each start)
    remove_tree(win / "me/Desktop")
    remove(start)
    notes = launcher.inject()
    assert launcher.enabled() and "no Discord shortcuts" in notes[0]
    launcher.uninject()

    if sys.platform == "win32":  # a real shortcut, of somebody with a ü in their name
        links, lnk, target = launcher.PowerShellLinks(), win / "Discord.lnk", r"C:\Users\Jürgen\Discord\Update.exe"
        links.write(lnk, target, "--processStart Discord.exe", target + ",0", "C:\\")
        assert links.read(lnk)["target"] == target, links.read(lnk)

    # macOS: the Dock's settings as a plist in memory; the real one goes through `defaults`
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
    launcher.inject()  # repair: still one saved Discord tile
    assert len(launcher.load_manifest()["files"]) == 1
    launcher.uninject()
    assert dock.data == before  # the Dock exactly as it was
    # Discord not in the Dock: says where to open oncord instead
    launcher.DOCK = FakeDock({"persistent-apps": [safari]})
    assert "Launchpad" in launcher.inject()[0]
    launcher.uninject()
    launcher.MAC = launcher.discord_installs.MAC = False

    print("launcher tests passed")


if __name__ == "__main__":
    test_launcher()
