# SPDX-License-Identifier: GPL-3.0-or-later
"""windows/oncord.py and windows/proxy_main.py with a pretend Windows: message boxes in front of Discord, files of
another version, uninstalling while Discord is open, and the proxy that ends with Discord."""

import contextlib
import hashlib
import importlib
import importlib.util
import os
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "core"))
import discord_window

import discord_installs
import updater

tmp = Path(tempfile.mkdtemp(prefix="oncord-win-"))


def load(name):
    spec = importlib.util.spec_from_file_location("oncord_test_" + name, REPO / "windows" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


win, proxy = load("oncord"), load("proxy_main")


def leaves(call, *args):
    try:
        call(*args)
    except SystemExit as e:
        return e.code
    return None


def test_box():
    """It belongs to Phoenix's window, which is on again afterwards; without one it still opens."""
    switched, asked = [], []
    u = SimpleNamespace(
        MessageBoxW=lambda *a: asked.append(a) or 7,
        EnableWindow=lambda *a: switched.append(a),
        IsWindowEnabled=lambda h: True,
    )
    real = discord_window.user32, discord_window.find, discord_window.no_typing
    discord_window.no_typing = lambda _u: contextlib.nullcontext()
    try:
        discord_window.user32 = lambda: u
        for window in (5, None):
            discord_window.find = lambda _u, _program, window=window: window
            assert win.box("text", 4) == 7 and asked.pop() == (window, "text", "oncord", 4)
        assert switched == [(5, True)]
    finally:
        discord_window.user32, discord_window.find, discord_window.no_typing = real


def test_typing():
    """While a box is open, letters and Space never reach it: Y would press &Yes. The rest does."""
    hooks = []
    u = SimpleNamespace(
        hook=lambda fn: fn,
        this_thread=lambda: 3,
        message=lambda m: SimpleNamespace(message=m[0], wParam=m[1]),
        SetWindowsHookExW=lambda *a: hooks.append(a) or 9,
        UnhookWindowsHookEx=lambda h: hooks.remove(hooks[0]) if h == 9 else None,
        CallNextHookEx=lambda *a: 0,
    )
    down, up, char, alt, alt_char, ime, click, command = 0x100, 0x101, 0x102, 0x104, 0x106, 0x109, 0x201, 0x111
    with discord_window.no_typing(u):
        ((kind, check, _, thread),) = hooks
        assert (kind, thread) == (-1, 3)
        for key in (*b"YNOC 09", 0xBC, 0xE5):  # 0xE5: an input method has it
            assert check(0, 0, (down, key)) == check(0, 0, (alt, key)) == 1, key
        for message in (char, alt_char, ime):
            assert check(0, 0, (message, ord("y"))) == 1, message
        for message in ((down, 0x0D), (down, 0x09), (down, 0x25), (down, 0x1B), (alt, 0x73), (up, 89), (click, 1)):
            assert check(0, 0, message) == 0, message
        assert check(0, 0, (command, 6)) == 0 and check(2, 0, (down, ord("Y"))) == 0  # 2: a menu's
    assert not hooks


def test_window():
    """Not one that is hidden, minimised, switched off or hangs, and only Phoenix's."""
    windows = {1: "", 2: "hidden", 3: "off", 4: "small", 5: "hangs", 6: "other", 7: "", 8: ""}

    def name(h, out, _size):
        out.value = "Zed::Window" if windows[h] != "other" and h != 1 else "Notepad"
        return 1

    u = SimpleNamespace(
        GetForegroundWindow=lambda: 1,
        each_window=lambda fn: fn,
        EnumWindows=lambda fn, _: all(fn(h, 0) for h in windows),
        IsWindowVisible=lambda h: windows[h] != "hidden",
        IsWindowEnabled=lambda h: windows[h] != "off",
        IsIconic=lambda h: windows[h] == "small",
        IsHungAppWindow=lambda h: windows[h] == "hangs",
        GetClassNameW=name,
    )
    assert discord_window.find(u) == 7
    # two Discords open: the box is for the one oncord uses. Windows may not say whose a window is
    u.program = lambda h: {7: "Discord.exe", 8: "DiscordCanary.exe"}[h]
    assert discord_window.find(u, "DiscordCanary.exe") == 8 and discord_window.find(u, "discord.exe") == 7
    assert discord_window.find(u, "DiscordPTB.exe") is None
    u.program = lambda h: ""
    assert discord_window.find(u, "DiscordCanary.exe") == 7


def test_repair():
    win.HERE, win.ROOT = tmp / "bundle", tmp / "app"
    updater.ROOT = updater.BUNDLE = win.HERE
    updater.UPDATE_DIR = tmp / "update"
    updater.REPAIRED = updater.UPDATE_DIR / "repaired.txt"
    for folder in (win.HERE, win.ROOT, updater.UPDATE_DIR):
        folder.mkdir()
    (win.HERE / "VERSION").write_text("1.2.3\n")
    files = win.ROOT / "oncord-inject.exe", win.ROOT / "oncord.dll"
    for f in files:
        f.write_text("new")
    shown, ran = [], []
    win.show = lambda text, kind: shown.append(text)
    popen, updater.subprocess.Popen = updater.subprocess.Popen, lambda cmd, **_kw: ran.append(cmd)
    try:
        files[1].write_text("old")
        assert leaves(win.repair, files) is None and not shown  # a checkout has no list
        new = hashlib.sha256(b"new").hexdigest()
        (win.HERE / "hooks.sha256").write_text(f"{new}  oncord.dll\r\n{new}  oncord-inject.exe\r\n{new}  other.dll\r\n")
        # no setup here: it says what to do, and Discord opens
        assert leaves(win.repair, files) is None and shown == [win.MIXED] and not ran
        # the setup runs, once: if that didn't help, never again
        setup = updater.UPDATE_DIR / "oncord-setup-1.2.3.exe"
        setup.write_text("")
        assert leaves(win.repair, files) == 0 and ran == [[str(setup), "/S", "/RELAUNCH", f"/D={win.ROOT}"]]
        assert leaves(win.repair, files) is None and len(ran) == 1 and len(shown) == 2
        files[1].write_text("new")
        assert leaves(win.repair, files) is None and len(shown) == 2 and not updater.REPAIRED.exists()
        files[1].unlink()  # an antivirus took it
        assert leaves(win.repair, files) == 0 and len(ran) == 2
        assert leaves(win.repair, files) is None and len(shown) == 2  # main() says that one is missing
    finally:
        updater.subprocess.Popen = popen


def test_uninstall():
    done, shown = [], []
    win.stop_proxy, win.drop_replaced = lambda: done.append("proxy"), lambda: False
    argv = sys.argv

    def uninstall(*args, open_=True, answer=1, closes=True):
        done.clear()
        shown.clear()
        win.open_with_oncord = lambda: ["Discord.exe"] if open_ else []
        win.discord_closes = lambda name: done.append("discord") or closes
        win.show = lambda text, kind: shown.append(text) or answer
        sys.argv = ["oncord.exe", "uninstall", *args]
        return leaves(win.main), list(done), len(shown)

    try:
        assert uninstall(open_=False) == (0, ["proxy"], 0)
        assert uninstall() == (0, ["discord", "proxy"], 1)
        assert uninstall(answer=2) == (2, [], 1)
        assert uninstall(closes=False) == (2, ["discord"], 2)
        assert uninstall("quiet") == (0, ["discord", "proxy"], 0)
        assert uninstall("quiet", closes=False) == (0, ["discord", "proxy"], 0)
    finally:
        sys.argv = argv


def ends_after(*used):
    """Seconds until the proxy ends. used: is it in use, at each look; after that never."""
    looks, slept = list(used), []
    proxy.wait_until_unused(lambda: looks.pop(0) if looks else False, slept.append)
    return sum(slept)


class Windows:
    """Pretends to be tasklist, taskkill and Popen. programs: {program: does it have oncord.dll?}"""

    CREATE_NO_WINDOW = DETACHED_PROCESS = DEVNULL = 0

    exit, blocked = 0, ()  # of oncord-inject.exe; the programs that can't start

    def __init__(self, **programs):
        self.open = {f"{name}.exe": ours for name, ours in programs.items()}
        self.started, self.killed = [], []

    def run(self, cmd, **_kw):
        if cmd[0] == "taskkill":
            self.killed.append(cmd[-1])
            self.open.pop(cmd[-1], None)
            return None
        name = cmd[-1].split(" eq ")[1]
        there = name in self.open and (
            "/m" not in cmd or (self.open[name] and cmd[cmd.index("/m") + 1] == "oncord.dll")
        )
        return SimpleNamespace(stdout=f'"{name}","{len(name)}","Console","1","9 K"\n' if there else "INFO: none\n")

    def Popen(self, cmd, **_kw):
        if Path(cmd[0]).name in self.blocked:
            raise FileNotFoundError(cmd[0])
        self.started.append(cmd)
        return SimpleNamespace(wait=lambda: self.exit)


def test_canary():
    """Only Canary has Phoenix, and the normal Discord is open beside it: that one always stays open."""
    win = load("oncord")
    home = tmp / "canary"
    exe = home / "DiscordCanary/phoenix-2.0.9/DiscordCanary.exe"
    win.ROOT, win.HERE, win.DATA = home / "app", home / "bundle", home / "oncord"
    updater.BUNDLE, updater.UPDATE_DIR = win.HERE, home / "update"
    updater.REPAIRED = updater.UPDATE_DIR / "repaired.txt"
    for folder in (exe.parent, home / "Discord", win.ROOT, win.HERE, win.DATA, updater.UPDATE_DIR):
        folder.mkdir(parents=True)
    exe.write_text("")
    (win.HERE / "VERSION").write_text("1.2.3\n")
    inject, dll = win.ROOT / "oncord-inject.exe", win.ROOT / "oncord.dll"
    for f in (inject, dll):
        f.write_text("new")
    asked, answer = [], [6]
    win.show = lambda text, kind: asked.append(text) or answer[0]
    start_proxy = win.start_proxy
    win.start_proxy, win.ca_bundle, win.port_open = lambda: None, lambda: "", lambda: False
    win.launcher_module, win.core_module = lambda: None, importlib.import_module
    win.time = SimpleNamespace(sleep=lambda s: None, strftime=time.strftime)
    real = discord_installs.folder, discord_installs.WINDOWS, updater.subprocess, sys.argv, updater.ROOT
    discord_installs.folder, discord_installs.WINDOWS = lambda d: home / d.program, True
    os.environ.pop("ONCORD_PHOENIX", None)
    os.environ["ONCORD_CANARY"] = "1"

    def run(windows, *args):
        win.subprocess, sys.argv = windows, ["oncord.exe", *args]
        updater.subprocess = windows
        asked.clear()
        return leaves(win.main)

    start = [str(inject), str(dll), str(exe)]
    try:
        for recorded in (None, "canary"):  # do Canary's shortcuts open oncord?
            if recorded:
                (win.DATA / "launcher.json").write_text('{"discord": "canary"}')
            # Restart Discord
            w = Windows(Discord=False, DiscordCanary=True)
            assert run(w, "restart") is None and w.started == [start], (w.started, asked)
            assert w.killed == ["DiscordCanary.exe", "oncord-proxy.exe"] and w.open == {"Discord.exe": False}
            # the box after an update: No, then Yes
            old = win.ROOT / "oncord.dll.1.old"
            for reply, killed in ((7, []), (6, ["DiscordCanary.exe"])):
                old.mkdir()  # can't be deleted, like one that is loaded
                answer[0], w = reply, Windows(Discord=False, DiscordCanary=True)
                assert run(w) is None and asked == [win.UPDATED] and w.killed == killed and w.started == [start]
                old.rmdir()
            # Canary is open without oncord: said, and nothing is closed
            w = Windows(DiscordCanary=False)
            assert run(w) == 1 and "running without oncord" in asked[0] and not w.killed and not w.started
            # uninstalling
            answer[0], w = 1, Windows(Discord=False, DiscordCanary=True)
            assert run(w, "uninstall") == 0 and asked == [win.UNINSTALL]
            assert w.killed == ["DiscordCanary.exe", "oncord-proxy.exe"] and w.open == {"Discord.exe": False}
            answer[0], w = 2, Windows(DiscordPTB=False, DiscordCanary=True)
            assert run(w, "uninstall") == 2 and not w.killed
            w = Windows(Discord=False, DiscordPTB=False)
            assert run(w, "uninstall") == 0 and not asked and w.killed == ["oncord-proxy.exe"]
            # moved to the normal Discord with Canary still open: both have oncord.dll
            w = Windows(Discord=True, DiscordCanary=True, DiscordPTB=False)
            assert run(w, "uninstall", "quiet") == 0 and w.open == {"DiscordPTB.exe": False}
        # an oncord.dll of another version: the setup runs, then opens oncord. No Discord is closed for it
        new = hashlib.sha256(b"new").hexdigest()
        (win.HERE / "hooks.sha256").write_text(f"{new}  oncord.dll\n{new}  oncord-inject.exe\n")
        dll.write_text("old")
        setup = updater.UPDATE_DIR / "oncord-setup-1.2.3.exe"
        setup.write_text("")
        w = Windows(Discord=False)
        assert run(w) == 0 and w.started == [[str(setup), "/S", "/RELAUNCH", f"/D={win.ROOT}"]] and not w.killed
        dll.write_text("new")
        assert run(w) is None and w.started[1:] == [start] and not asked and not w.killed

        # broken, and no setup to repair it: a box, then the Discord of the shortcut opens without oncord
        setup.unlink()
        without = "\n\nDiscord opens without oncord for now."
        update = exe.parent.parent / "Update.exe"
        normal, plain = [str(update), "--processStart", "DiscordCanary.exe"], [str(exe), "discord://-/x"]
        for f in (dll, inject):
            f.unlink()
            for blocked, opened in (((), normal), (("Update.exe",), plain)):
                w = Windows(Discord=False)
                w.blocked = blocked
                assert run(w, "discord://-/x") == 1 and w.started == [opened] and not w.killed, w.started
                assert asked == [win.MISSING.format(f) + without], asked
            f.write_text("new")
        # the proxy is missing. A Discord that is still open with oncord is cut off, so it closes first
        win.start_proxy, win.proxy_cmd = start_proxy, lambda: ["oncord-proxy.exe"]
        for programs, killed in (({"Discord": False}, []), ({"DiscordCanary": True}, ["DiscordCanary.exe"])):
            w = Windows(**programs)
            w.blocked = ("oncord-proxy.exe",)
            assert run(w) == 1 and w.started == [normal] and w.killed == killed, (w.started, w.killed)
            assert asked == [win.MISSING.format("oncord-proxy.exe") + without], asked
        win.start_proxy = lambda: None
        # oncord-inject.exe couldn't load oncord.dll, and said so itself
        w = Windows()
        w.exit = 1
        assert run(w) is None and w.started == [start, normal] and not asked

        # as people have it: Canary isn't used
        del os.environ["ONCORD_CANARY"]
        no, refreshed = discord_installs.NO_CANARY, []
        win.launcher_module = lambda: SimpleNamespace(refresh=lambda: refreshed.append(1))
        w = Windows(DiscordCanary=False)  # its shortcuts opened oncord: it opens without, and they are given back
        update.write_text("")
        assert run(w) == 1 and asked == [no] and w.started == [normal] and refreshed == [1] and not w.killed
        w = Windows(DiscordCanary=True)
        assert run(w, "restart") == 1 and asked == [no] and w.started == [normal] and refreshed == [1, 1]
        (win.DATA / "launcher.json").unlink()
        w = Windows(DiscordCanary=False)
        assert run(w) == 1 and asked == [no] and not w.started and not w.killed and len(refreshed) == 2
        (home / "Discord/Update.exe").write_text("")  # the normal Discord, without Phoenix
        w = Windows(DiscordCanary=False)
        assert run(w) is None and not asked and w.started[0][-1] == "Discord.exe" and not w.killed
        stable = home / "Discord/phoenix-2.0.1/Discord.exe"
        stable.parent.mkdir()
        stable.write_text("")
        w = Windows(DiscordCanary=False)
        assert run(w) is None and w.started == [[*start[:2], str(stable)]] and not asked and not w.killed
    finally:
        os.environ.pop("ONCORD_CANARY", None)
        discord_installs.folder, discord_installs.WINDOWS, updater.subprocess, sys.argv, updater.ROOT = real


def test_proxy_ends():
    assert proxy.DISCORDS == tuple(f"{d.program}.exe".lower() for d in discord_installs.ALL)
    assert ends_after() == 90  # Discord never came
    assert ends_after(True) == 5 + 30
    assert ends_after(True, *[False] * 5, True) == 35 + 30  # a restart in between
    real = proxy.discord_runs
    os.environ["LOCALAPPDATA"] = str(tmp)
    opened = tmp / "oncord" / "update" / "opened"
    try:
        proxy.discord_runs = lambda: False
        updater.status["state"] = "current"
        assert not proxy.in_use()
        updater.status["state"] = "updating"
        assert proxy.in_use()
        updater.status["state"] = "ready"
        win.DATA = tmp / "oncord"
        win.someone_opened_discord()  # Discord is about to start
        assert proxy.in_use()
        os.utime(opened, (time.time() - 61,) * 2)
        assert not proxy.in_use()
        proxy.discord_runs = lambda: True
        assert proxy.in_use()
    finally:
        proxy.discord_runs = real
    assert sys.platform == "win32" or proxy.discord_runs()  # can't tell: it stays


if __name__ == "__main__":
    test_box()
    test_window()
    test_repair()
    test_uninstall()
    test_canary()
    test_proxy_ends()
    print("windows launcher ok")
