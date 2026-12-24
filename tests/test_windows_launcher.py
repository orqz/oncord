# SPDX-License-Identifier: GPL-3.0-or-later
"""windows/oncord.py and windows/proxy_main.py with a pretend Windows: message boxes in front of Discord, files of
another version, uninstalling while Discord is open, and the proxy that ends with Discord."""

import hashlib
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
    real = discord_window.user32, discord_window.find
    try:
        discord_window.user32 = lambda: u
        for window in (5, None):
            discord_window.find = lambda _u, window=window: window
            assert win.box("text", 4) == 7 and asked.pop() == (window, "text", "oncord", 4)
        assert switched == [(5, True)]
    finally:
        discord_window.user32, discord_window.find = real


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
        win.discord_with_oncord = lambda: {"1"} if open_ else set()
        win.discord_closes = lambda: done.append("discord") or closes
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


def test_proxy_ends():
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
    test_proxy_ends()
    print("windows launcher ok")
