# SPDX-License-Identifier: GPL-3.0-or-later
"""windows/oncord.py and windows/proxy_main.py with a pretend Windows."""

import contextlib
import hashlib
import importlib
import importlib.util
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "core"))
import discord_window
import windows_programs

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


def test_box_in_front():
    """Every error box asks for MB_SETFOREGROUND and MB_TOPMOST, the injector's too."""
    shown, real = [], (win.box, win.sys)
    win.box = lambda msg, kind: shown.append(kind)
    win.sys = SimpleNamespace(platform="win32", stderr=sys.stderr)
    dialogs = os.environ.pop("ONCORD_NO_DIALOG", None)
    try:
        win.show("text", 0x10)
    finally:
        win.box, win.sys = real
        if dialogs is not None:
            os.environ["ONCORD_NO_DIALOG"] = dialogs
    assert shown == [0x50010]
    source = (REPO / "windows" / "inject.c").read_text(encoding="utf-8")
    calls = [line for line in source.splitlines() if "MessageBoxW(" in line]
    assert len(calls) == 1 and "MB_SETFOREGROUND | MB_TOPMOST" in calls[0], calls


def test_typing():
    """While a box is open, letters and Space never reach it: Y would press &Yes."""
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
        assert leaves(win.repair, files) is None and shown == [win.MIXED] and not ran
        setup = updater.UPDATE_DIR / "oncord-setup-1.2.3.exe"
        setup.write_text("")
        assert leaves(win.repair, files) == 0 and ran == [[str(setup), "/S", "/RELAUNCH", f"/D={win.ROOT}"]]
        assert leaves(win.repair, files) is None and len(ran) == 1 and len(shown) == 2
        files[1].write_text("new")
        assert leaves(win.repair, files) is None and len(shown) == 2 and not updater.REPAIRED.exists()
        files[1].unlink()  # an antivirus took it
        assert leaves(win.repair, files) == 0 and len(ran) == 2
        assert leaves(win.repair, files) is None and len(shown) == 2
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
    """core/windows_programs.py and Popen. programs: {program: does it have oncord.dll?}"""

    DETACHED_PROCESS = DEVNULL = 0

    pid, exit, blocked = 40, 0, ()  # of oncord-inject.exe; the programs that can't start
    ends_with = {}  # what oncord-inject.exe leaves open, as programs
    sure = True

    def __init__(self, **programs):
        self.open = {f"{name}.exe": ours for name, ours in programs.items()}
        self.started, self.killed, self.children = [], [], []

    def running(self, name):
        return {len(name)} if name in self.open else set()

    def _name(self, pid):
        return next(name for name in self.open if len(name) == pid)

    def loads(self, pid, dlls):
        return self.open[self._name(pid)] and "oncord.dll" in dlls

    def path(self, pid):
        name = self._name(pid)
        return str(self.root / name if name == "oncord-proxy.exe" else discord_folder(name) / "phoenix-2.0.9" / name)

    def listening_ports(self, _pids):
        return set()

    def end(self, pid, is_it):
        if not is_it(self.path(pid)):
            return False
        self.killed.append(self._name(pid))
        del self.open[self._name(pid)]
        return True

    def end_child(self, parent, name):
        self.children.append((parent.pid, name))
        return self.sure

    def Popen(self, cmd, **_kw):
        if Path(cmd[0]).name in self.blocked:
            raise FileNotFoundError(cmd[0])
        self.started.append(cmd)
        self.env = _kw.get("env")
        return SimpleNamespace(pid=self.pid, wait=lambda: self.open.update(self.ends_with) or self.exit)


def discord_folder(name):
    return discord_installs.folder(discord_installs.of_program(name))


def test_proxy_port():
    win = load("oncord")
    win.DATA = tmp / "ports"
    win.proxy_answers = lambda: True
    ready = win.DATA / "native-ready"
    attempts = []
    runs, listens = set(), set()  # no proxy
    windows = SimpleNamespace(
        running=lambda name: runs, listening_ports=lambda pids: listens if pids == {123} else set()
    )
    win.programs = lambda: windows

    def spawn(cmd, stdout, **kwargs):
        attempts.append(int(cmd[cmd.index("--mode") + 1].split("@")[1]))
        if len(attempts) == 1:
            stdout.write(b"[WinError 10048] address already in use")
            return SimpleNamespace(poll=lambda: 1)
        proxy.bind(("127.0.0.1", attempts[-1]))
        proxy.listen()
        ready.write_text("123")
        return SimpleNamespace(poll=lambda: None)

    win.subprocess = SimpleNamespace(CREATE_NO_WINDOW=0, DETACHED_PROCESS=0, DEVNULL=-3, Popen=spawn)
    with (
        patch.dict(os.environ),
        patch("paths.config_dir", return_value=win.DATA),
        socket.socket() as busy,
        socket.socket() as proxy,
    ):
        os.environ.pop("ONCORD_PORT", None)
        busy.bind(("127.0.0.1", 0))  # no listener, but a second bind fails
        win.PORT = busy.getsockname()[1]
        os.environ["ONCORD_PORT"] = str(win.PORT)
        try:
            win.start_proxy()
        except win.Broken:
            assert not attempts
        else:
            raise AssertionError("explicit port was replaced")
        del os.environ["ONCORD_PORT"]
        win.start_proxy()
        assert len(attempts) == 2 and busy.getsockname()[1] not in attempts
        assert win.PORT == attempts[-1] == proxy.getsockname()[1] and win.port_open()
        win.proxy_cmd = lambda: ["oncord-proxy.exe"]
        selected = win.PORT
        runs, listens = {123}, {selected}
        win.PORT = busy.getsockname()[1]
        win.start_proxy()
        assert win.PORT == selected and len(attempts) == 2
        # opened twice with the port taken: the second one waits, then uses the first one's
        win.PORT = busy.getsockname()[1]
        waits = []
        windows.listening_ports = lambda pids: listens if waits else set()

        @contextlib.contextmanager
        def first_one_ends():
            waits.append(1)
            yield

        alone, win.one_at_a_time = win.one_at_a_time, first_one_ends
        win.start_proxy()
        assert waits == [1] and win.PORT == selected and len(attempts) == 2
        win.one_at_a_time = alone
        # opened twice: the other one's addon hasn't loaded yet
        ready.unlink()
        win.start_proxy()
        assert win.PORT == selected and len(attempts) == 2
        # Windows doesn't say: whoever answers on the port is ours
        runs = None
        win.start_proxy()
        assert win.PORT == selected and len(attempts) == 2
        # there is no proxy, so it's another program's port
        runs = set()
        assert win.proxy_ports() == set() and not win.proxy_runs()


def test_proxy_hangs():
    """It has the port but doesn't answer: another one takes its place, unless Discord is open."""
    win = load("oncord")
    done = []
    win.DATA, win.port_open = tmp / "hangs", lambda: not done
    win.proxy_runs = lambda: not done
    win.stop_proxy = lambda: done.append("stopped")
    win.launch_proxy = lambda ready: done.append("started") or True
    win.proxy_cmd = lambda: ["oncord-proxy.exe"]
    win.available_port = lambda port: port
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        win.PORT = s.getsockname()[1]
        assert not win.proxy_answers(0.2)
        answers, win.proxy_answers = win.proxy_answers, lambda: False
        win.open_with_oncord = lambda: ["Discord.exe"]
        win.start_proxy()
        assert done == []
        win.open_with_oncord = list
        win.start_proxy()
        assert done == ["stopped", "started"]

        def one():
            c = s.accept()[0]
            c.recv(999)
            c.sendall(b"HTTP/1.1 404 Not Found\r\n\r\n")
            c.close()

        s.accept()[0].close()  # the try above
        threading.Thread(target=one, daemon=True).start()
        assert answers(10)


def test_own_port():
    """The port that a program started by Discord inherits is ours only if the user set it."""
    with patch.dict(os.environ, ONCORD_PORT="50123", ONCORD_PORT_AUTO="1"):
        assert load("oncord").PORT == 47443 and "ONCORD_PORT" not in os.environ
    with patch.dict(os.environ, ONCORD_PORT="50123"):
        assert load("oncord").PORT == 50123 and os.environ["ONCORD_PORT"] == "50123"


def test_listening_ports():
    here, everywhere = int.from_bytes(bytes((127, 0, 0, 1)), sys.byteorder), 0
    rows = [(here, 47443, 10), (here, 50000, 20), (everywhere, 50001, 20)]
    table = [len(rows)]
    for address, port, pid in rows:
        table += [2, address, int.from_bytes(port.to_bytes(2, "big"), sys.byteorder), 0, 0, pid]
    assert windows_programs._ports(table, {20}) == {50000}
    if sys.platform != "win32":
        assert windows_programs.listening_ports({1}) is None and windows_programs.running("x.exe") is None
        return
    with socket.socket() as mine:
        mine.bind(("127.0.0.1", 0))
        assert windows_programs.listening_ports({os.getpid()}) == set()
        mine.listen()
        assert windows_programs.listening_ports({os.getpid()}) == {mine.getsockname()[1]}
        assert windows_programs.listening_ports({0}) == set()


def test_this_program():
    """Windows' own answers about the Python that runs this."""
    if sys.platform != "win32":
        return
    import ctypes

    me, path = os.getpid(), windows_programs.path(os.getpid())
    assert Path(path).is_file() and me in windows_programs.running(Path(path).name.upper())
    assert windows_programs.running("nobody-has-this.exe") == set()
    assert windows_programs.loads(me, {"kernel32.dll"}) and not windows_programs.loads(me, {"oncord.dll"})
    asked = []
    assert not windows_programs.end(me, lambda path: asked.append(path)) and asked == [path]
    assert ctypes.sizeof(ctypes.c_void_p) == 8


def test_stops_only_its_own_proxy():
    win = load("oncord")
    win.ROOT = tmp / "own"
    win.ROOT.mkdir()
    paths = {1: str(win.ROOT / "oncord-proxy.exe"), 2: str(tmp / "own-too" / "oncord-proxy.exe"), 3: ""}
    ended = []
    win.programs = lambda: SimpleNamespace(
        running=lambda name: set(paths) if name == "oncord-proxy.exe" else set(),
        end=lambda pid, is_it: is_it(paths[pid]) and ended.append(pid),
    )
    win.stop_proxy()
    assert ended == [1], ended


def test_proxy_start():
    win = load("oncord")
    win.DATA = tmp / "start"
    win.DATA.mkdir()
    ready = win.DATA / "native-ready"
    win.time = SimpleNamespace(sleep=lambda s: None)
    child = SimpleNamespace(poll=lambda: None)
    said = b""

    def spawn(cmd, stdout, **kwargs):
        stdout.write(said)
        return child

    win.subprocess = SimpleNamespace(CREATE_NO_WINDOW=0, DETACHED_PROCESS=0, DEVNULL=-3, Popen=spawn)
    win.port_open = lambda: True
    assert win.launch_proxy(ready)  # a slow PC: the port is open, the addon still loads
    win.port_open = lambda: False
    for poll, said, answer in ((None, b"", "broken"), (1, b"[WinError 10013]", False), (1, b"other", "broken")):
        child.poll = lambda poll=poll: poll
        try:
            got = win.launch_proxy(ready)
        except win.Broken:
            got = "broken"
        assert got == answer, (poll, said, got)

    class Reserved:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def bind(self, where):
            if where[1]:
                raise PermissionError(13, "reserved")

        def getsockname(self):
            return ("127.0.0.1", 50000)

    win.socket = SimpleNamespace(socket=Reserved)
    with patch.dict(os.environ):
        os.environ.pop("ONCORD_PORT", None)
        assert win.available_port(47443) == 50000


def test_blocked_program():
    """An antivirus that checks a new file refuses it for a moment, or for good."""
    import files

    win = load("oncord")

    def refused(code):
        e = (PermissionError if code == 5 else OSError)(13, "Access is denied")
        e.winerror = code
        return e

    left = []

    def spawn(cmd, **_more):
        if left:
            raise left.pop()
        return "runs"

    win.subprocess = SimpleNamespace(Popen=spawn)
    ticks = iter(range(1000))
    clock = SimpleNamespace(monotonic=lambda: next(ticks), sleep=lambda s: None)
    with patch.object(files, "os", SimpleNamespace(name="nt")), patch.object(files, "time", clock):
        left[:] = [refused(5), refused(5)]
        assert win.start(["C:/o/oncord-proxy.exe"]) == "runs"
        for code in (5, 225, 4551, 4556, 4581):
            left[:] = [refused(code) for _ in range(20)]
            try:
                win.start(["C:/o/oncord-proxy.exe"])
            except win.Broken as e:
                assert str(e) == win.BLOCKED.format("oncord-proxy.exe")
            else:
                raise AssertionError(code)
        left[:] = [refused(8)]
        try:
            win.start(["x"])
        except OSError as e:
            assert e.winerror == 8  # something else: said as it is


def test_ends_only_its_own_child():
    """Three programs with one name: the one that the ended program had started, a stranger, and one whose parent is
    another program that ended."""
    if sys.platform != "win32":
        assert windows_programs.end_child(None, "Discord.exe") is False
        return
    python = getattr(sys, "_base_executable", sys.executable)  # a venv's own only starts that one
    sleeps = [python, "-c", "import time; time.sleep(120)"]
    code = f"import subprocess, sys; print(subprocess.Popen({sleeps}, stdout=subprocess.DEVNULL).pid); sys.exit(5)"

    def start_and_end():
        p = subprocess.Popen([python, "-c", code], stdout=subprocess.PIPE, text=True)
        return p, p.communicate()[0].strip()

    def runs(pid):
        return int(pid) in windows_programs.running(Path(python).name)

    stranger = subprocess.Popen(sleeps)
    (first, child), (second, other) = start_and_end(), start_and_end()
    try:
        assert first.returncode == 5 and runs(child) and runs(other)
        name = Path(python).name
        assert windows_programs.end_child(first, "Discord.exe") is True and runs(child), "another name"
        assert windows_programs.end_child(first, name.upper()) is True
        for _ in range(50):
            if not runs(child):
                break
            time.sleep(0.1)
        assert not runs(child) and runs(other) and stranger.poll() is None
        assert windows_programs.end_child(first, name) is True, "nothing left"
    finally:
        stranger.kill()
        windows_programs.end_child(second, name)


def test_canary():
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
        windows.root, win.programs = win.ROOT, lambda: windows
        updater.subprocess = windows
        asked.clear()
        return leaves(win.main)

    start = [str(inject), str(dll), str(exe)]
    try:
        for recorded in (None, "canary"):  # do Canary's shortcuts open oncord?
            if recorded:
                (win.DATA / "launcher.json").write_text('{"discord": "canary"}')
            proxy_too = {"oncord-proxy": False}
            w = Windows(Discord=False, DiscordCanary=True, **proxy_too)
            assert run(w, "restart") is None and w.started == [start], (w.started, asked)
            assert w.env["ONCORD_PORT"] == str(win.PORT) and w.env["ONCORD_PORT_AUTO"] == "1"
            with patch.dict(os.environ, ONCORD_PORT=str(win.PORT)):  # set by the user
                fixed = Windows(Discord=False, DiscordCanary=True)
                assert run(fixed, "restart") is None and "ONCORD_PORT_AUTO" not in fixed.env
            assert w.killed == ["DiscordCanary.exe", "oncord-proxy.exe"] and w.open == {"Discord.exe": False}
            old = win.ROOT / "oncord.dll.1.old"
            for reply, killed in ((7, []), (6, ["DiscordCanary.exe"])):
                old.mkdir()  # can't be deleted, like one that is loaded
                answer[0], w = reply, Windows(Discord=False, DiscordCanary=True)
                assert run(w) is None and asked == [win.UPDATED] and w.killed == killed and w.started == [start]
                old.rmdir()
            w = Windows(DiscordCanary=False)
            assert run(w) == 1 and "running without oncord" in asked[0] and not w.killed and not w.started
            answer[0], w = 1, Windows(Discord=False, DiscordCanary=True, **proxy_too)
            assert run(w, "uninstall") == 0 and asked == [win.UNINSTALL]
            assert w.killed == ["DiscordCanary.exe", "oncord-proxy.exe"] and w.open == {"Discord.exe": False}
            answer[0], w = 2, Windows(DiscordPTB=False, DiscordCanary=True, **proxy_too)
            assert run(w, "uninstall") == 2 and not w.killed
            w = Windows(Discord=False, DiscordPTB=False, **proxy_too)
            assert run(w, "uninstall") == 0 and not asked and w.killed == ["oncord-proxy.exe"]
            w = Windows(Discord=True, DiscordCanary=True, DiscordPTB=False)
            assert run(w, "uninstall", "quiet") == 0 and w.open == {"DiscordPTB.exe": False}
        new = hashlib.sha256(b"new").hexdigest()
        (win.HERE / "hooks.sha256").write_text(f"{new}  oncord.dll\n{new}  oncord-inject.exe\n")
        dll.write_text("old")
        setup = updater.UPDATE_DIR / "oncord-setup-1.2.3.exe"
        setup.write_text("")
        w = Windows(Discord=False)
        assert run(w) == 0 and w.started == [[str(setup), "/S", "/RELAUNCH", f"/D={win.ROOT}"]] and not w.killed
        dll.write_text("new")
        assert run(w) is None and w.started[1:] == [start] and not asked and not w.killed

        without = "\n\nDiscord opens without oncord for now."
        update = exe.parent.parent / "Update.exe"
        normal, plain = [str(update), "--processStart", "DiscordCanary.exe"], [str(exe), "discord://-/x"]
        # what an antivirus took isn't put back without a word, though the setup is still here
        inject.unlink()
        w = Windows(Discord=False)
        assert run(w) == 1 and asked == [win.MISSING.format(inject) + without] and w.started == [normal]
        inject.write_text("new")
        setup.unlink()
        for f in (dll, inject):
            f.unlink()
            for blocked, opened in (((), normal), (("Update.exe",), plain)):
                w = Windows(Discord=False)
                w.blocked = blocked
                assert run(w, "discord://-/x") == 1 and w.started == [opened] and not w.killed, w.started
                assert asked == [win.MISSING.format(f) + without], asked
            f.write_text("new")
        # a Discord that is still open with oncord is cut off, so it closes first
        win.start_proxy, win.proxy_cmd = start_proxy, lambda: ["oncord-proxy.exe"]
        for programs, killed in (({"Discord": False}, []), ({"DiscordCanary": True}, ["DiscordCanary.exe"])):
            w = Windows(**programs)
            w.blocked = ("oncord-proxy.exe",)
            assert run(w) == 1 and w.started == [normal] and w.killed == killed, (w.started, w.killed)
            assert asked == [win.MISSING.format("oncord-proxy.exe") + without], asked
        win.start_proxy = lambda: None
        w = Windows()
        w.exit = 1
        assert run(w) is None and w.started == [start, normal] and not asked
        # an antivirus ended it: before Discord ran, or when it already did
        told = [win.BLOCKED.format(inject.name) + without]
        # somebody can have opened a Discord meanwhile: none is ended by its name
        unsure = [win.BLOCKED.format(inject.name) + win.LEFT_OPEN + without]
        for ours, sure, opened, said in (
            (False, True, [start, normal], told),
            (False, False, [start, normal], unsure),
            (True, True, [start], []),
        ):
            w = Windows()
            w.exit, w.ends_with, w.sure = 5, {exe.name: ours}, sure
            assert run(w) == (1 if said else None) and w.started == opened, w.started
            assert w.children == ([(w.pid, exe.name)] if said else []) and asked == said, (w.children, asked)
            assert not w.killed and exe.name in w.open, w.killed

        del os.environ["ONCORD_CANARY"]
        no, refreshed = discord_installs.NO_CANARY, []
        win.launcher_module = lambda: SimpleNamespace(refresh=lambda: refreshed.append(1))
        w = Windows(DiscordCanary=False)
        update.write_text("")
        assert run(w) == 1 and asked == [no] and w.started == [normal] and refreshed == [1] and not w.killed
        w = Windows(DiscordCanary=True)
        assert run(w, "restart") == 1 and asked == [no] and w.started == [normal] and refreshed == [1, 1]
        (win.DATA / "launcher.json").unlink()
        w = Windows(DiscordCanary=False)
        assert run(w) == 1 and asked == [no] and not w.started and not w.killed and len(refreshed) == 2
        (home / "Discord/Update.exe").write_text("")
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
    assert proxy.DISCORDS == tuple(f"{d.program}.exe".lower() for d in discord_installs.allowed())
    assert ends_after() == 90
    assert ends_after(True) == 5 + 30
    assert ends_after(True, *[False] * 5, True) == 35 + 30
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
        win.someone_opened_discord()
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
    test_typing()
    test_window()
    test_repair()
    test_uninstall()
    test_proxy_port()
    test_listening_ports()
    test_this_program()
    test_stops_only_its_own_proxy()
    test_proxy_start()
    test_blocked_program()
    test_ends_only_its_own_child()
    test_canary()
    test_proxy_ends()
    print("windows launcher ok")
