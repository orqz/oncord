# SPDX-License-Identifier: GPL-3.0-or-later
"""core/file_picker.py with made-up programs and a made-up session bus. No window is opened."""

import base64
import os
import socket
import struct
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
os.environ["ONCORD_DATA_DIR"] = tempfile.mkdtemp(prefix="oncord-test-")
HERE = tempfile.mkdtemp(prefix="oncord-test-")
os.environ["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={HERE}/no-bus"  # never the real one
import file_picker as fp


def test_programs():
    runs, answer, tools = [], {}, {"powershell": "ps", "zenity": "z", "kdialog": "k"}

    def run(cmd, **more):
        runs.append((cmd, more))
        if "error" in answer:
            raise answer["error"]
        return SimpleNamespace(returncode=answer.get("code", 0), stdout=answer.get("out", b""))

    def no_portal(*_):
        raise OSError

    fake_sys = SimpleNamespace(platform="win32")
    real = fp.subprocess, fp.sys, fp.shutil, fp._ask_portal
    fp.subprocess = SimpleNamespace(
        run=run, DEVNULL=-3, PIPE=-1, TimeoutExpired=subprocess.TimeoutExpired, CREATE_NO_WINDOW=0x08000000
    )
    fp.sys, fp.shutil, fp._ask_portal = fake_sys, SimpleNamespace(which=tools.get), no_portal
    try:
        names = ["C:/\u03b1 b/x.JSON", "C:/b.png"]
        answer["out"] = base64.b64encode("\n".join(names).encode())
        assert fp.pick("T", many=True) == [Path(n) for n in names]
        cmd, more = runs[-1]
        assert cmd[0] == "ps" and more["creationflags"] == 0x08000000 and more["timeout"] == fp.PICK_TIMEOUT
        env = {k: v for k, v in more["env"].items() if k.startswith("ONCORD_PICK")}
        assert env == dict(
            zip(
                [f"ONCORD_PICK_{k}" for k in "TITLE FILTER FOLDER MANY OWNER".split()],
                ["T", "", "", "1", ""],
                strict=True,
            )
        )
        assert all(k in fp._PICK_PS for k in env), "the script reads them all"
        assert fp.pick("T", ending=".json", about="a backup", start="C:/d") == [Path(names[0])]
        env = runs[-1][1]["env"]
        assert env["ONCORD_PICK_FILTER"] == "a backup (*.json)|*.json" and env["ONCORD_PICK_FOLDER"] == "C:/d"
        fp.pick("T", ending=(".mp3", ".wav"), about="Sounds")
        assert runs[-1][1]["env"]["ONCORD_PICK_FILTER"] == "Sounds (*.mp3, *.wav)|*.mp3;*.wav"
        assert fp.pick("T") == [Path(names[0])], "one, unless many is asked for"
        answer["out"] = b""
        assert fp.pick("T") == []  # cancelled

        for fake_sys.platform, program in (("darwin", "osascript"), ("linux", "zenity")):
            answer.update(out="/home/\u03b1/x.json\n/home/b\n".encode(), code=0)
            assert fp.pick("T", many=True, start="/s") == [Path("/home/\u03b1/x.json"), Path("/home/b")]
            assert runs[-1][0][0] == program and "/s" in " ".join(runs[-1][0])
            answer["code"] = 1
            assert fp.pick("T") == []
        answer.update(code=0, out=b"/home/X.MP3\n")
        sounds = {"ending": (".mp3", ".wav"), "about": "Sounds"}
        assert fp.pick("T", **sounds) == [Path("/home/X.MP3")]
        assert "--file-filter=Sounds | *.mp3 *.MP3 *.wav *.WAV" in runs[-1][0]
        fake_sys.platform = "darwin"
        assert fp.pick("T", **sounds) and 'of type {"mp3", "public.audio", "wav"}' in " ".join(runs[-1][0])
        assert fp.pick("T", ending=".json") == [] and '{"json", "public.json"}' in " ".join(runs[-1][0])
        fake_sys.platform = "linux"
        answer.update(code=0, out=b"/home/x.txt\n")
        assert fp.pick("T", ending=".json") == []
        del tools["zenity"]
        answer["out"] = b"/home/x.json\n"
        assert fp.pick("T") == [Path("/home/x.json")] and runs[-1][0][0] == "kdialog"
        answer["error"] = subprocess.TimeoutExpired("k", 1)
        assert fp.pick("T") == []
        answer["error"] = FileNotFoundError()
        assert fp.pick("T") is None
        del tools["kdialog"]
        count = len(runs)
        assert fp.pick("T") is None and len(runs) == count, "nothing to ask with"
        with fp._picking:  # one is open already
            assert fp.pick("T") == []
    finally:
        fp.subprocess, fp.sys, fp.shutil, fp._ask_portal = real


class User32:
    """Three windows: another program's in front, the old Discord's, Phoenix's."""

    names = {1: "Notepad", 2: "Chrome_WidgetWin_1", 7: "Zed::Window", 8: "Zed::Window"}

    def __init__(self, front):
        self.front, self.off, self.woken = front, set(), threading.Event()

    def GetForegroundWindow(self):
        return self.front

    def IsWindowVisible(self, h):
        return h != 8

    def IsWindowEnabled(self, h):
        return h not in self.off

    def IsIconic(self, h):
        return False

    IsHungAppWindow = IsIconic

    def GetClassNameW(self, h, name, size):
        name.value = self.names[h]
        return len(name.value)

    def each_window(self, fn):
        return fn

    def EnumWindows(self, fn, _):
        return all(fn(h, 0) for h in self.names)

    def EnableWindow(self, h, on):
        (self.off.discard if on else self.off.add)(h)

    def PostMessageW(self, h, *message):
        assert (h, *message) == (7, 0, 0, 0)
        self.woken.set()


def test_owner():
    """Windows: the dialog belongs to Phoenix's window, which is on again however the dialog ends."""
    assert fp.discord_window.find(User32(7)) == fp.discord_window.find(User32(1)) == 7
    u = User32(7)
    owners = []

    def run(ps, window, *_):
        owners.append(window)
        u.EnableWindow(7, False)  # what the dialog does
        if u.front == 7:
            assert u.woken.wait(10), "Phoenix has the keyboard: it's asked to hand it over"
        return b""

    real = fp.discord_window.user32, fp._run_script
    fp.discord_window.user32, fp._run_script = lambda: u, run
    try:
        assert fp._ask_windows("T", False, None, "", "") == [""] and owners == [7] and not u.off
        u.names = {1: "Notepad"}
        u.front = 1
        fp._ask_windows("T", False, None, "", "")
        assert owners == [7, None]
    finally:
        fp.discord_window.user32, fp._run_script = real


def test_values():
    """Written and read back, and against bytes worked out by hand."""
    for sig, value in (
        ("a{sv}", {"a": ("b", True), "bc": ("as", ["x", "yz"]), "d": ("a(sa(us))", [("n", [(0, "*.json")])])}),
        ("(yvx)", (1, ("u", 7), -5)),
        ("ay", list(b"/home\0")),
        ("a{sv}", {}),
    ):
        out = bytearray(b"\1" * 3)  # an odd start: the padding counts from the message's beginning
        fp._put(out, sig, value)
        back, end = fp._get(bytes(out), 3, sig)
        bare = {k: v[1] for k, v in value.items()} if isinstance(value, dict) else value
        assert end == len(out) and back == ((1, 7, -5) if sig == "(yvx)" else bare), (sig, back)
    out = bytearray()
    fp._put(out, "a{sv}", {"m": ("b", True)})
    want = struct.pack("<II", 16, 0) + struct.pack("<I", 1) + b"m\0" + b"\1b\0" + bytes(3) + struct.pack("<I", 1)
    assert bytes(out) == want, out


class Portal(threading.Thread):
    """A session bus with a portal on it. reply: (code, results), or None for no portal."""

    def __init__(self, path, reply):
        super().__init__(daemon=True)
        self.reply, self.asked = reply, []
        self.server = socket.socket(socket.AF_UNIX)
        self.server.bind(path)
        self.server.listen()
        self.start()

    def send(self, kind, sig, values, **fields):
        body = bytearray()
        at = 0
        for v in values:
            end = fp._end(sig, at)
            fp._put(body, sig[at:end], v)
            at = end
        head = bytearray(struct.pack("<cBBBII", b"l", kind, 0, 1, len(body), 9))
        numbers = {"path": (1, "o"), "member": (3, "s"), "error": (4, "s"), "reply": (5, "u")}
        listed = [(numbers[k][0], (numbers[k][1], v)) for k, v in fields.items()] + [(8, ("g", sig))]
        fp._put(head, "a(yv)", listed)
        head.extend(bytes(-len(head) % 8))
        self.conn.sendall(head + body)

    def run(self):
        self.conn, _ = self.server.accept()
        f = self.conn.makefile("rb")
        assert f.readline() == b"\0AUTH EXTERNAL " + str(os.getuid()).encode().hex().encode() + b"\r\n"
        self.conn.sendall(b"OK 1234\r\n")
        assert f.readline() == b"BEGIN\r\n"
        while head := f.read(16):
            size, serial, n = struct.unpack_from("<III", head, 4)
            rest = f.read(n + -n % 8 + size)
            fields = dict(fp._get(head + rest, 12, "a(yv)")[0])
            sig, body, at, part, args = fields.get(8, ""), rest[len(rest) - size :], 0, 0, []
            while part < len(sig):
                end = fp._end(sig, part)
                v, at = fp._get(body, at, sig[part:end])
                args.append(v)
                part = end
            self.asked.append((fields[3], args))
            if fields[3] == "Hello":
                self.send(4, "s", [":1.7"], path="/org/freedesktop/DBus", member="NameAcquired")  # before the answer
                self.send(2, "s", [":1.7"], reply=serial)
            elif fields[3] == "OpenFile" and self.reply is None:
                self.send(3, "s", ["nobody"], reply=serial, error="org.freedesktop.DBus.Error.ServiceUnknown")
            elif fields[3] == "OpenFile":
                path = f"/org/freedesktop/portal/desktop/request/1_7/{args[2]['handle_token']}"
                self.send(4, "ua{sv}", [0, {"uris": ("as", ["file:///other"])}], path=path + "x", member="Response")
                self.send(4, "ua{sv}", self.reply, path=path, member="Response")  # as early as it can be
                self.send(2, "o", [path], reply=serial)
            else:
                self.send(2, "", [], reply=serial)


def test_portal():
    results = {
        "choices": ("a(ss)", []),
        "current_filter": ("(sa(us))", ("All", [(0, "*")])),
        "uris": ("as", ["file:///home/a%20b/%CE%B1.png", "file:///home/%FF.bin", "https://x.example/no"]),
        "writable": ("b", False),
    }
    for n, (reply, want) in enumerate(
        (
            ([0, results], [Path("/home/a b/\u03b1.png"), Path(os.fsdecode(b"/home/\xff.bin"))]),
            ([1, {}], []),
            ([2, {}], None),
            (None, None),
        )
    ):
        path = f"{HERE}/bus{n}"
        portal = Portal(path, reply)
        os.environ["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={path},guid=12"
        real, fp.shutil = fp.shutil, SimpleNamespace(which=lambda _: None)
        try:
            assert fp.pick("Add files", many=True, start="/s") == want, n
        finally:
            fp.shutil = real
        method, args = portal.asked[2]
        assert [a[0] for a in portal.asked] == ["Hello", "AddMatch", "OpenFile"] and args[:2] == ["", "Add files"]
        assert args[2]["multiple"] and bytes(args[2]["current_folder"]) == b"/s\0" and method == "OpenFile"


if __name__ == "__main__":
    test_programs()
    test_owner()
    test_values()
    if sys.platform == "linux":  # the others have their own window
        test_portal()
    print("open-file window ok")
