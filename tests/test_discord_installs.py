# SPDX-License-Identifier: GPL-3.0-or-later
"""Which Discord oncord uses when Discord PTB or Canary are there too, and that only its shortcuts, programs and
folders are touched."""

import json
import os
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "core"), str(ROOT / "installer")]
import oncord_installer as oi
from helpers import temp_home
from own_processes import only_ours

import discord_installs as di
import launcher
import phoenix_download

STABLE, PTB, CANARY = di.ALL
NAME = f"phx{os.getpid()}"  # a process called discord-phoenix would keep a real Discord from opening
SYSTEMS = {"linux": (False, False), "windows": (True, False), "mac": (False, True)}
PROGRAMS = {"linux": "bin/discord-phoenix", "windows": "{0.program}.exe", "mac": "{0.label}.app"}


def on(system, canary="1"):
    """canary: the switch that lets oncord use Discord Canary; people have it off."""
    os.environ["ONCORD_CANARY"] = canary
    home = temp_home("oncord-di-")
    os.environ.update(LOCALAPPDATA=str(home / "Local"), APPDATA=str(home / "Roaming"), USERPROFILE=str(home))
    for module in (di, launcher, oi, phoenix_download):
        module.WINDOWS, module.MAC = SYSTEMS[system]
    di._set_up_folders = list
    di._is_phoenix_app = lambda app: False  # /Applications of this Mac
    return home


def add(system, discord, version):
    program = di.folder(discord) / f"phoenix-{version}" / PROGRAMS[system].format(discord)
    program.parent.mkdir(parents=True)
    program.write_text("#!/bin/sh\n")
    program.chmod(0o755)
    return program


def test_choice():
    for system in SYSTEMS:
        on(system)
        assert di.used() is None and di.used(CANARY) is None
        old, new = (add(system, CANARY, v) for v in ("2.0.99999", "2.0.102200"))
        (di.folder(CANARY) / "phoenix-2.0.102300").mkdir()  # still being downloaded
        assert di.used() == CANARY and [p for _, p in di.phoenixes(CANARY)] == [new, old]
        assert di.version(di.phoenixes(CANARY)[0][0]) == "2.0.102200"
        di.folder(STABLE).mkdir(parents=True)
        assert di.used() == CANARY == di.used(CANARY)
        assert di.used(STABLE) is None, "a normal Discord without Phoenix for a moment doesn't become a Canary"
        add(system, PTB, "2.0.5")
        assert di.used() == PTB == di.used(CANARY)
        add(system, STABLE, "2.0.1")
        assert di.used() == STABLE == di.used(PTB) == di.used(STABLE)
    for name, discord in (
        ("Discord.exe", STABLE),
        ("DiscordCanary.exe", CANARY),
        ("Discord PTB.app", PTB),
        ("discord-phoenix", STABLE),
    ):
        assert di.of_program(Path("x") / name) == discord


def test_boot_state_when_the_folder_cannot_be_listed():
    """macOS doesn't let other apps look in Discord's folder: its phoenix/boot-state says which build is there."""
    for system in SYSTEMS:
        on(system)
        old = add(system, STABLE, "2.0.9")
        new = add(system, STABLE, "2.0.102170")
        state = di.folder(STABLE) / "phoenix/boot-state"
        state.parent.mkdir()
        state.write_text('{"schema": 1, "version": "2.0.102170", "attempts": 0, "stable": true}', encoding="utf-8")
        listed = Path.glob

        def denied(self, pattern):
            return iter(()) if pattern == "phoenix-*" else listed(self, pattern)

        with mock.patch.object(Path, "glob", denied):
            assert di.used() == STABLE and [p for _, p in di.phoenixes(STABLE)] == [new]
        assert [p for _, p in di.phoenixes(STABLE)] == [new, old], "listing it still finds every build"
        state.write_text("{", encoding="utf-8")
        with mock.patch.object(Path, "glob", denied):
            assert di.used() is None, "a damaged boot-state is not a build"


def test_launch_services_when_nothing_can_be_read():
    """macOS doesn't let other apps look in Discord's folder or read its files: LaunchServices still knows the
    phoenix-<version> apps that ran there."""
    on("mac")
    add("mac", STABLE, "2.0.9")
    new = add("mac", STABLE, "2.0.102170")
    ptb = add("mac", PTB, "2.0.5")
    paths = [
        "/Applications/Discord.app",
        str(new),
        str(di.folder(STABLE) / "phoenix-2.0.199999/Discord.app"),  # gone from disk, still in the list
        str(Path("/Users/someone/Library/Application Support/discord/phoenix-2.0.9/Discord.app")),  # not this home
        str(ptb),
    ]
    asked = []

    def osascript(cmd, **kw):
        asked.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "\n".join(paths).encode(), b"")

    denied = mock.patch.object(Path, "glob", lambda self, pattern: iter(()))
    with denied, mock.patch.object(di.subprocess, "run", osascript):
        assert di.used() == STABLE and [p for _, p in di.phoenixes(STABLE)] == [new]
        assert [p for _, p in di.phoenixes(PTB)] == [ptb], "each Discord only gets its own folder"
        assert asked[0][:3] == ["osascript", "-l", "JavaScript"] and asked[0][-1].startswith("com.hnc.")
    with denied, mock.patch.object(di.subprocess, "run", side_effect=OSError("no osascript")):
        assert di.used() is None, "a folder it can't read is still none"


def test_windows_shortcuts():
    home = on("windows")
    menu = home / "Roaming/Microsoft/Windows/Start Menu/Programs/Discord Inc"
    menu.mkdir(parents=True)

    class Links:
        def read(self, path):
            return json.loads(Path(path).read_text(encoding="utf-8"))

        def write(self, path, target, args, icon, workdir):
            Path(path).write_text(json.dumps({"target": target, "args": args, "icon": icon}))

    class Run(dict):
        def read(self, name):
            return self.get(name)

        def write(self, value, name):
            self[name] = value

    launcher.LINKS, launcher.RUN = Links(), Run()
    before = {}
    for d in (STABLE, CANARY):
        before[d] = json.dumps({"target": str(di.folder(d) / "Update.exe"), "args": "x", "icon": ""})
        (menu / f"{d.label}.lnk").write_text(before[d])
        launcher.RUN[d.program] = f"{d.program} starts"
    odd = home / "Desktop/Discord.lnk"
    odd.parent.mkdir()
    odd.write_text(before[CANARY])
    di.folder(STABLE).mkdir(parents=True)
    add("windows", CANARY, "2.0.2")

    def taken():
        return {d for d in (STABLE, CANARY) if (menu / f"{d.label}.lnk").read_text(encoding="utf-8") != before[d]}

    def starts_oncord():
        return {d for d in (STABLE, CANARY) if "oncord.exe" in launcher.RUN[d.program]}

    launcher.inject()
    assert taken() == starts_oncord() == {CANARY} and launcher.load_manifest()["discord"] == "canary"
    launcher.refresh()
    assert taken() == starts_oncord() == {CANARY}
    add("windows", STABLE, "2.0.1")
    launcher.refresh()
    assert taken() == starts_oncord() == {STABLE} and "discord" not in launcher.load_manifest()
    assert odd.read_text(encoding="utf-8") == before[CANARY]
    launcher.uninject()
    assert not taken() and not starts_oncord() and launcher.RUN["Discord"] == "Discord starts"
    shutil.rmtree(di.phoenixes(STABLE)[0][0])
    launcher.inject()
    assert taken() == starts_oncord() == {CANARY}
    os.environ["ONCORD_CANARY"] = ""
    launcher.refresh()
    assert not taken() and not starts_oncord() and not launcher.enabled()
    launcher.inject(again=True)
    assert taken() == starts_oncord() == {STABLE}, "ready for when the normal Discord has Phoenix"


def test_no_canary():
    """One that a test version of oncord used gets its shortcuts back."""
    for system in SYSTEMS:
        on(system, canary="")
        assert di.used() is None and not di.only_canary()
        add(system, CANARY, "2.0.9")
        assert di.used() is None is di.used(CANARY) and di.only_canary() and di.only_canary(CANARY)
        di.folder(STABLE).mkdir(parents=True)
        assert di.only_canary() and not di.only_canary(STABLE), "the normal Discord lost its Phoenix for a moment"
        add(system, PTB, "2.0.5")
        assert di.used() == PTB == di.used(CANARY) and not di.only_canary()
        add(system, STABLE, "2.0.1")
        assert di.used() == STABLE == di.used(CANARY) and not di.only_canary()

    for again in (False, True):
        for beside in (None, PTB, STABLE):
            home = on("linux")
            add("linux", CANARY, "2.0.9")
            own = home / ".local/share/applications/discord-canary.desktop"
            own.parent.mkdir(parents=True)
            own.write_text("[Desktop Entry]\nName=mine\n")
            launcher.inject()
            assert di.recorded(launcher.manifest_path()) == CANARY and "mine" not in own.read_text(encoding="utf-8")
            os.environ["ONCORD_CANARY"] = ""
            if beside:
                add("linux", beside, "2.0.1")
            launcher.inject(again)
            assert own.read_text(encoding="utf-8") == "[Desktop Entry]\nName=mine\n"
            assert not (home / ".local/bin/discord-canary").exists()
            assert di.recorded(launcher.manifest_path()) == beside
            assert len(list(own.parent.iterdir())) == (2 if beside else 1)


def test_damaged_note():
    on("linux")
    assert di.recorded(launcher.manifest_path()) is None
    launcher.inject()
    launcher.manifest_path().write_text("{", encoding="utf-8")
    assert di.recorded(launcher.manifest_path()) == STABLE
    launcher.uninject()
    assert not launcher.enabled()


def test_mac_dock():
    home = on("mac")
    (home / "Applications/oncord.app").mkdir(parents=True)

    def tile(name):
        return {"tile-data": {"file-data": {"_CFURLString": f"file:///Applications/{name}.app/"}}}

    class Dock:
        def __init__(self):
            self.data = plistlib.dumps({"persistent-apps": [tile("Discord"), tile("Discord%20Canary")]})

        def read(self):
            return plistlib.loads(self.data)

        def write(self, data):
            self.data = plistlib.dumps(data)

    launcher.DOCK = dock = Dock()
    before = dock.data
    add("mac", CANARY, "2.0.2")
    assert launcher.inject() == ["Dock: the Discord Canary icon now opens oncord"]
    first, second = dock.read()["persistent-apps"]
    assert first == tile("Discord") and "oncord.app" in str(second)
    launcher.uninject()
    assert dock.data == before
    launcher.inject()
    os.environ["ONCORD_CANARY"] = ""
    assert launcher.inject() == [] and dock.data == before and not launcher.enabled()


def test_windows_launcher():
    import importlib.util

    home = on("windows")
    spec = importlib.util.spec_from_file_location("oncord_win_discords", ROOT / "windows/oncord.py")
    win = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(win)
    ran = []
    win.subprocess = type("S", (), {"Popen": staticmethod(lambda cmd, **kw: ran.append(cmd))})
    di.folder(CANARY).mkdir(parents=True)
    (di.folder(CANARY) / "Update.exe").write_text("")
    assert win.newest_phoenix() is None and win.image(None) == "Discord.exe" and not win.open_normally()
    program = add("windows", CANARY, "2.0.2")
    assert win.newest_phoenix() == program and win.image(program) == "DiscordCanary.exe"
    win.DATA.mkdir(parents=True)
    (win.DATA / "launcher.json").write_text('{"files": [], "discord": "canary"}')
    assert win.image(None) == "DiscordCanary.exe" and win.open_normally()
    assert ran == [[str(di.folder(CANARY) / "Update.exe"), "--processStart", "DiscordCanary.exe"]]
    assert str(home) in ran[0][0]
    dll = (ROOT / "windows/oncord_win.c").read_text(encoding="utf-8")
    assert all(f'L"{d.program}.exe"' in dll for d in di.ALL), "Discord restarting itself keeps oncord"


def test_installer():
    on("linux")
    b = oi.Backend(log=lambda line: None)
    assert b.state()["note"] is None and phoenix_download.discord_folder() == di.folder(STABLE)
    di.folder(CANARY).mkdir(parents=True)
    assert "Discord Canary doesn't have it yet" in phoenix_download._no_discord()
    add("linux", CANARY, "2.0.102200")
    s = b.state()
    assert s["phoenix"][0] == "2.0.102200" and s["discord"] == "Discord Canary" and "test version" in s["note"]
    add("linux", STABLE, "2.0.9")
    s = b.state()
    assert s["phoenix"][0] == "2.0.9" and s["discord"] == "Discord" and s["note"] is None

    on("linux", canary="")
    kept = phoenix_download._why_not
    try:
        for why in (None, phoenix_download.OLD_DISCORD):
            phoenix_download._why_not = lambda why=why: why
            assert phoenix_download.why_not() == why and phoenix_download.offer() == phoenix_download.OFFER
        di.folder(CANARY).mkdir(parents=True)
        no = phoenix_download._no_discord()
        assert no == f"{di.NO_CANARY} {phoenix_download.INSTALL_NORMAL}"
        add("linux", CANARY, "2.0.102200")
        assert b.state()["phoenix"] is None and b.state()["note"] is None
        assert phoenix_download.offer() == f"{di.NO_CANARY} {phoenix_download.OFFER}"
        assert phoenix_download.why_not() == f"{di.NO_CANARY} {phoenix_download.OLD_DISCORD}"
        phoenix_download._why_not = phoenix_download._no_discord
        assert phoenix_download.why_not() == no
    finally:
        phoenix_download._why_not = kept

    ran = []
    on("windows")
    add("windows", STABLE, "2.0.9")
    kept, oi.windows_processes.called = oi.windows_processes.called, lambda name: ran.append(name) or []
    try:
        b = oi.Backend(log=lambda line: None)
        b.close_discord()
        assert [n for n in ran if n.startswith("Discord")] == ["Discord.exe"], ran
        b.data.mkdir(parents=True)
        (b.data / "launcher.json").write_text('{"files": [], "discord": "canary"}')
        ran.clear()
        b.close_discord()
        assert [n for n in ran if n.startswith("Discord")] == ["Discord.exe", "DiscordCanary.exe"], ran
    finally:
        oi.windows_processes.called = kept


def test_linux_script():
    if not sys.platform.startswith("linux"):
        return
    home = on("linux")
    data = home / ".local/share/oncord"
    data.mkdir(parents=True)
    script = (ROOT / "oncord").read_text(encoding="utf-8")
    choice = script[script.index("CONFIG=$HOME") : script.index('if [[ "${1:-}" == "--restart"')]
    start = f'set -euo pipefail\nONCORD_DIR="{ROOT}"\n. "{ROOT}/launchers/common.sh"\nPHX_NAMES=({NAME})\n'

    def bash(end, **more):
        env = dict(os.environ, HOME=str(home), XDG_DATA_HOME=str(home / ".local/share"), **more)
        r = subprocess.run(["bash", "-c", start + choice + end], env=env, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        return r.stdout.strip()

    def used():
        key, _, program = bash('echo "${PHX_BIN:+$KEY} $PHX_BIN"').partition(" ")
        python = di.used(di.recorded(data / "launcher.json"))
        assert (python.key if python else "") == key, (python, key)
        assert program == (str(di.phoenixes(python)[0][1]) if python else "")
        return python

    assert used() is None
    canary = add("linux", CANARY, "2.0.102200")
    assert used() == CANARY
    di.folder(STABLE).mkdir()
    (data / "launcher.json").write_text('{\n  "version": 1,\n  "files": []\n}\n')
    assert used() is None, "injected for the normal Discord"
    apps, command = home / ".local/share/applications", home / ".local/bin"
    (data / "launcher.json").unlink()
    launcher.inject(again=True)
    entry = (apps / "discord-canary.desktop").read_text(encoding="utf-8")
    assert "\nName=Discord Canary\n" in entry and (command / "discord-canary").exists()
    assert not (apps / "discord.desktop").exists() and not (command / "discord").exists()
    assert used() == CANARY and bash("recorded_discord") == "canary"
    assert bash('echo "$KEY"', ONCORD_PHOENIX=str(canary.parent.parent)) == "canary"
    add("linux", STABLE, "2.0.1")
    assert used() == STABLE
    bash('move_shortcuts "$KEY"')
    assert (apps / "discord.desktop").exists() and (command / "discord").exists()
    assert not (apps / "discord-canary.desktop").exists() and not (command / "discord-canary").exists()
    assert bash("recorded_discord") == "stable"

    # Canary's Phoenix has the same process name
    running = []
    try:
        phoenix_download.PHOENIX = NAME
        for discord in (CANARY, STABLE):
            program = di.phoenixes(discord)[0][1].with_name(NAME)
            program.write_bytes(Path(shutil.which("bash")).read_bytes())  # (some systems' sleep looks at its own name)
            program.chmod(0o755)
            running.append(subprocess.Popen([str(program), "-c", "read"], env={}, stdin=subprocess.PIPE))
        env = {"ONCORD_PORT": "1"}
        running.append(subprocess.Popen([str(canary.with_name(NAME)), "-c", "read"], env=env, stdin=subprocess.PIPE))
        theirs, normal, ours = (p.pid for p in running)
        found = {int(p) for p in bash("phoenix_pids").split()}
        assert normal in found and ours in found and theirs not in found, (found, theirs)
        assert {theirs, normal, ours} <= {int(p) for p in bash("KEY=; phoenix_pids").split()}, "the proxy counts all"
        program = di.phoenixes(STABLE)[0][1]
        program.unlink()
        assert used() is None
        found = {int(p) for p in bash("phoenix_pids").split()}
        assert normal in found and ours in found and theirs not in found, (found, theirs)
        program.write_text("")
        closing = phoenix_download.phoenix_pids([PTB, CANARY])
        assert normal in closing and theirs not in closing
    finally:
        for p in running:
            p.kill()
            p.wait()


def test_scripts_without_canary():
    if not sys.platform.startswith("linux"):
        return
    assert f'NO_CANARY="{di.NO_CANARY}"' in (ROOT / "launchers/common.sh").read_text(encoding="utf-8")
    said = di.NO_CANARY.removeprefix("oncord ")

    def run(system, *args, **more):
        path = ROOT / ("macos/oncord" if system == "mac" else "oncord")
        text = path.read_text(encoding="utf-8").replace("/usr/libexec/PlistBuddy", "echo 2.0.9; :")
        env = dict(os.environ, HOME=str(home), ONCORD_NO_DIALOG="1", ONCORD_PORT="1", **more)
        for name in ("XDG_DATA_HOME", "XDG_BIN_HOME", "ONCORD_PHOENIX"):
            env.pop(name, None)
        env["PATH"] = f"{home}/.local/bin:{home}/real:/usr/bin:/bin"
        r = subprocess.run(["bash", "-c", text, str(path), *args], env=env, capture_output=True, text=True, timeout=60)
        return r.returncode, r.stdout + r.stderr

    for system in ("linux", "mac"):
        home = on(system, canary="")
        code, out = run(system)
        assert code == 1 and "Canary" not in out and "Phoenix" in out, out
        if system == "mac":
            app = di.folder(CANARY) / "phoenix-2.0.9/Discord Canary.app/Contents"
            (app / "Helpers/Discord Canary Helper (Media Engine).app").mkdir(parents=True)
            program = app / "MacOS/Discord Canary"
            program.parent.mkdir()
            program.write_text("")
            program.chmod(0o755)
        else:
            add("linux", CANARY, "2.0.9")
        assert run(system) == (1, f"oncord: {said}\n")

    home = on("linux")
    add("linux", CANARY, "2.0.9")
    real = home / "real/discord-canary"
    real.parent.mkdir()
    real.write_text('#!/bin/sh\necho "the real one: $1"\n')
    real.chmod(0o755)
    for args, answer in (((), (1, f"oncord: {said}\n")), (("--discord", "x"), (0, "the real one: x\n"))):
        os.environ.pop("XDG_DATA_HOME", None)
        os.environ["ONCORD_CANARY"] = "1"
        launcher.inject()
        assert (home / ".local/bin/discord-canary").exists()
        os.environ["ONCORD_CANARY"] = ""
        assert run("linux", *args) == answer
        assert not launcher.enabled() and not (home / ".local/bin/discord-canary").exists()


if __name__ == "__main__":
    only_ours()
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
    print("discord installs ok")
