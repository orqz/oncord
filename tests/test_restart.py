# SPDX-License-Identifier: GPL-3.0-or-later
"""Restart Discord, and opening oncord while Discord is open: it ends with oncord loaded, or says what to do. Runs the
real `oncord` with a stand-in Phoenix, under another process name so it never gets in the way of a real one."""

import importlib.util
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest import mock

from own_processes import only_ours

only_ours()

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "core"))
os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"
tmp = Path(tempfile.mkdtemp(prefix="oncord-restart-"))
NAME = f"phx{os.getpid()}"
FAKE = """
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <signal.h>
#include <unistd.h>
int main(int argc, char **argv) {
    const char *how = getenv("FAKE"), *native = getenv("ONCORD_NATIVE");
    if (how && !strcmp(how, "hangs")) signal(SIGTERM, SIG_IGN);
    printf("phoenix native=%s port=%s %s\\n", native ? native : "on", getenv("ONCORD_PORT"), argc > 1 ? argv[1] : "");
    if (how && !strcmp(how, "frozen")) puts("another instance runs and didn't take this launch; exiting");
    fflush(stdout);
    if (how && (!strcmp(how, "frozen") || !strcmp(how, "hands over"))) return 0;
    sleep(60);
    return 0;
}
"""


def launcher_tests():
    root, home, phx = tmp / "oncord", tmp / "home", tmp / "phoenix-9.9.9"
    data = home / ".local/share/oncord"
    for d in (root / "preload", root / "core", root / "plugins", phx / "bin", data / "mitmproxy", tmp / "bin"):
        d.mkdir(parents=True)
    shutil.copytree(REPO / "launchers", root / "launchers")
    script = (REPO / "oncord").read_text(encoding="utf-8")
    names = "PHX_NAMES=(discord-phoenix DiscordDevelopm)"
    assert names in script
    script = script.replace(names, f"PHX_NAMES=({NAME})").replace("for b in discord-phoenix ", f"for b in {NAME} ")
    (root / "oncord").write_text(script)
    (root / "preload/Makefile").write_text("all:\n\t@true\n")
    for so in ("oncord_preload.so", "oncord_preload.aarch64.so"):
        (root / "preload" / so).write_text("")
    (data / "mitmproxy/mitmproxy-ca-cert.pem").write_text("")
    subprocess.run(["cc", "-xc", "-", "-o", str(phx / "bin" / NAME)], input=FAKE.encode(), check=True)
    (tmp / "bin/notify-send").write_text(f'#!/bin/sh\necho "$4" >>"{tmp}/told"\n')
    (tmp / "bin/notify-send").chmod(0o755)
    (tmp / "told").write_text("")
    log = data / "phoenix.log"
    server = socket.socket()  # stands for the proxy
    server.bind(("127.0.0.1", 0))
    server.listen(100)
    port = str(server.getsockname()[1])
    env = {"PATH": f"{tmp}/bin:/usr/bin:/bin", "HOME": str(home), "USER": os.environ.get("USER", "me")}
    env.update(ONCORD_PORT=port, ONCORD_PHOENIX=str(phx))

    def oncord(*args, **more):
        log.write_text("")
        (tmp / "told").write_text("")
        done = subprocess.run(
            ["bash", str(root / "oncord"), *args], env=dict(env, **more), capture_output=True, text=True, timeout=60
        )
        time.sleep(0.4)
        lines = [line for line in log.read_text(encoding="utf-8").splitlines() if "ld.so" not in line]
        return done, lines, (tmp / "told").read_text(encoding="utf-8")

    def opened(**more):
        p = subprocess.Popen([str(phx / "bin" / NAME)], env=dict(env, **more), stdout=subprocess.DEVNULL)
        started.append(p)
        time.sleep(0.2)
        return p

    def ours():
        pids = subprocess.run(["pgrep", "-x", NAME], capture_output=True, text=True).stdout.split()
        return [int(p) for p in pids if is_running(p)]

    def is_running(pid):  # an ended one can wait to be collected
        return ") Z " not in Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")

    if not os.environ.get("CI"):
        assert os.getpid() < 10, "not in a pid namespace of its own"
    started = []
    try:
        # open already: the second one gets the link, without the native part, and nothing is said
        first = opened()
        done, out, told = oncord("--discord", "--url", "--", "discord://-/x", FAKE="hands over")
        assert done.returncode == 0 and told == "", (done, told)
        assert out == [f"phoenix native=0 port={port} discord://-/x"], out
        assert (data / "update/opened").exists(), "the updater isn't told"
        # it doesn't answer: say so, with its process
        done, out, told = oncord("--discord", FAKE="frozen")
        assert done.returncode == 1 and f"(process {first.pid})" in told, (done, told)
        # Restart Discord: the old one goes, a new one with the native part starts
        done, out, told = oncord("--restart", "")
        assert done.returncode == 0 and told == "" and first.wait(5) is not None
        assert out == [f"phoenix native=on port={port} "], out
        (new,) = ours()
        os.kill(new, signal.SIGKILL)
        # one that ignores being asked is ended
        first = opened(FAKE="hangs")
        done, out, told = oncord("--restart", "")
        assert done.returncode == 0 and first.wait(5) == -signal.SIGKILL and len(out) == 1, (done, out)
        (new,) = ours()
        os.kill(new, signal.SIGKILL)
        # Discord open without oncord
        first = subprocess.Popen([str(phx / "bin" / NAME)], env={"PATH": "/usr/bin"}, stdout=subprocess.DEVNULL)
        started.append(first)
        time.sleep(0.2)
        done, out, told = oncord("--discord")
        assert done.returncode == 1 and "open without oncord" in told and out == [], (done, told)
        first.kill()
        first.wait()
        # no Phoenix there
        done, out, told = oncord("--restart", "", ONCORD_PHOENIX=str(tmp / "gone"))
        assert done.returncode == 1 and "no Discord Phoenix found" in told, (done, told)
        # a newer Phoenix that is still being downloaded is skipped
        channel = home / ".config/discord"
        channel.mkdir(parents=True)
        shutil.copytree(phx, channel / "phoenix-2.0.9")
        (channel / "phoenix-2.0.10").mkdir()
        done, out, told = oncord(ONCORD_PHOENIX="", FAKE="hands over")
        assert done.returncode == 0 and "starting phoenix-2.0.9\n" in done.stdout, done
    finally:
        for p in started:
            p.kill()
        for pid in ours():
            os.kill(pid, signal.SIGKILL)
        server.close()


def button_tests():
    """What Restart Discord runs on each system."""
    import settings_page

    if os.name == "nt":
        ran = []
        with mock.patch.object(settings_page.subprocess, "Popen", lambda cmd, **kw: ran.append(cmd)):
            settings_page.restart_discord()
        assert ran == [[str(settings_page.updater.ROOT / "oncord.exe"), "restart"]], ran
        return
    for platform, script in (("linux", "oncord"), ("darwin", "macos/oncord")):
        ran = []
        real, settings_page.subprocess.Popen = settings_page.subprocess.Popen, lambda cmd, **kw: ran.append(cmd)
        was, sys.platform = sys.platform, platform
        try:
            settings_page.restart_discord()
        finally:
            sys.platform, settings_page.subprocess.Popen = was, real
        assert ran == [["bash", str(settings_page.updater.ROOT / script), "--restart", str(os.getpid())]], ran
        assert "close_for_restart" in (REPO / script).read_text(encoding="utf-8")


def windows_tests():
    spec = importlib.util.spec_from_file_location("oncord_win_restart", REPO / "windows/oncord.py")
    win = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(win)
    ran = []

    class Failed(Exception):
        pass

    def fail(text):
        raise Failed(text)

    def popen(cmd, **kw):
        ran.append(cmd)
        return type("P", (), {"wait": staticmethod(lambda: 0)})

    fake = {"CREATE_NO_WINDOW": 0, "run": staticmethod(lambda *a, **kw: None), "Popen": staticmethod(popen)}
    win.subprocess = type("S", (), fake)
    win.time = type("T", (), {"sleep": staticmethod(lambda s: None)})
    win.fail, win.port_open = fail, lambda: False
    installs = win.core_module("discord_installs")
    installs.folder, win.DATA = lambda discord: tmp / discord.program, tmp / "no-data"
    (tmp / "Discord").mkdir()
    (tmp / "Discord/Update.exe").write_text("")
    win.newest_phoenix = lambda: None

    def main(*args, open_=()):
        ran.clear()
        win.tasklist = lambda *a: set(open_)
        sys.argv = ["oncord.exe", *args]
        try:
            win.main()
        except Failed as e:
            return str(e)
        return None

    argv = sys.argv
    try:
        # a restart never ends in the normal Discord: it says what's wrong
        assert "didn't close" in main("restart", open_=["1"]) and ran == []
        assert "isn't installed" in main("restart") and ran == []
        # opened from Discord's own shortcut without Phoenix: the normal one, as before
        assert main() is None and ran == [[str(tmp / "Discord/Update.exe"), "--processStart", "Discord.exe"]]
        # updated while Discord was open: its oncord.dll, renamed by the setup, can't be deleted yet
        win.ROOT, win.newest_phoenix = tmp / "app", lambda: tmp / "Discord.exe"
        (win.ROOT / "proxy.1.old").mkdir(parents=True)
        for f in ("oncord.exe.1.old", "oncord.dll", "oncord-inject.exe", "oncord.dll.1.old"):
            (win.ROOT / f).write_text("")
        held, asked, closed, answer = win.ROOT / "oncord.dll.1.old", [], [], [7]  # 7: No
        real_unlink = Path.unlink

        def unlink(path, **kw):
            if path == held and not closed:
                raise PermissionError(path)
            real_unlink(path, **kw)

        win.discord_without_oncord, win.start_proxy = lambda name: False, lambda: None
        win.ca_bundle, win.launcher_module = lambda: "", lambda: None
        win.show = lambda text, kind: asked.append(text) or answer[0]
        win.close_discord = lambda name: closed.append(1)
        started = [[str(win.ROOT / "oncord-inject.exe"), str(win.ROOT / "oncord.dll"), str(tmp / "Discord.exe")]]
        with mock.patch.object(Path, "unlink", unlink):
            assert main(open_=["1"]) is None and ran == started and len(asked) == 1 and not closed
            left = {f.name for f in win.ROOT.iterdir()}
            assert left == {"oncord.dll", "oncord-inject.exe", held.name}, left
            answer[0] = 6  # Yes: only then Discord is closed, and opens with the new one
            assert main(open_=["1"]) is None and ran == started and len(asked) == 2 and closed
            assert main(open_=["1"]) is None and len(asked) == 2 and not held.exists()  # and that's it
    finally:
        sys.argv = argv
    dll = (REPO / "windows/oncord_win.c").read_text(encoding="utf-8")
    assert "if (!loaded)\n        MessageBoxW(" in dll


try:
    if sys.platform.startswith("linux") and shutil.which("cc") and shutil.which("make") and shutil.which("pgrep"):
        launcher_tests()
    button_tests()
    windows_tests()
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print("restart ok")
