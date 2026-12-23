# SPDX-License-Identifier: GPL-3.0-or-later
"""The system's open-file window, from the proxy: pick("Choose a picture") returns the chosen paths.

Linux: the desktop's own through its portal (the one Phoenix uses), else zenity or kdialog. Windows: PowerShell,
macOS: osascript. Nothing is opened or read here, only chosen."""

import base64
import os
import secrets
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import unquote_to_bytes, urlsplit

from logs import log, what

PICK_TIMEOUT = 10 * 60  # seconds, then the window closes
_picking = threading.Lock()


def pick(title, many=False, ending=None, about="", start=None):
    """The chosen files as a list of Paths: [] if it was cancelled or one is open already, None if this system has no
    such window. It blocks until the window closes: call it on its own thread.
    ending: only files like ".json", which the window calls `about`. start: the folder to begin in."""
    if not _picking.acquire(blocking=False):
        return []
    try:
        ask = {"win32": _ask_windows, "darwin": _ask_mac}.get(sys.platform, _ask_linux)
        names = ask(title, many, ending, about, str(start or ""))
        if names is None:
            return None
        paths = [Path(os.fsdecode(n)) for n in names if n]
        return [p for p in paths if not ending or p.name.lower().endswith(ending)][: None if many else 1]
    except ValueError as e:
        log.warning("open-file window: %s", what(e))
        return []
    finally:
        _picking.release()


def _run(cmd, **more):
    """A program's stdout, b"" if it was cancelled, failed or timed out, or None if it couldn't start."""
    try:
        done = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=PICK_TIMEOUT,
            **more,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        log.warning("open-file window: %s", type(e).__name__)
        return b"" if isinstance(e, subprocess.TimeoutExpired) else None
    return done.stdout if done.returncode == 0 else b""


def _lines(out):
    return None if out is None else out.rstrip(b"\r\n").split(b"\n")


# Base64, so the console code page can't mangle the paths. The dialog belongs to Discord's window, as Discord's own would:
# it stays in front of it, and Windows switches that window off until it's answered. Where that window wasn't found, its
# owner is a form nobody sees, but really shown: that has a taskbar button, and making it topmost again lifts the dialog
# too, once that is up.
_PICK_PS = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$ask = New-Object System.Windows.Forms.OpenFileDialog
$ask.Title = $env:ONCORD_PICK_TITLE
if ($env:ONCORD_PICK_FILTER) { $ask.Filter = $env:ONCORD_PICK_FILTER }
if ($env:ONCORD_PICK_FOLDER) { $ask.InitialDirectory = $env:ONCORD_PICK_FOLDER }
$ask.Multiselect = $env:ONCORD_PICK_MANY -eq '1'
function Answer($result) {
    if ($result -eq [System.Windows.Forms.DialogResult]::OK) {
        [Console]::Out.Write([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($ask.FileNames -join "`n")))
    }
    exit
}
if ($env:ONCORD_PICK_OWNER) {
    $discord = $null
    try {
        Add-Type -ReferencedAssemblies System.Windows.Forms -TypeDefinition @'
public class OncordOwner : System.Windows.Forms.IWin32Window {
    System.IntPtr handle;
    public OncordOwner(long window) { handle = new System.IntPtr(window); }
    public System.IntPtr Handle { get { return handle; } }
}
'@
        $discord = New-Object OncordOwner ([long]$env:ONCORD_PICK_OWNER)
    } catch {}
    if ($discord) { Answer ($ask.ShowDialog($discord)) }
}
$top = New-Object System.Windows.Forms.Form
$top.Text = $env:ONCORD_PICK_TITLE
$top.FormBorderStyle = 'None'
$top.StartPosition = 'CenterScreen'
$top.Size = New-Object System.Drawing.Size 1, 1
$top.Opacity = 0
$top.TopMost = $true
$top.Show()
$top.Activate()
$lift = New-Object System.Windows.Forms.Timer
$lift.Interval = 300
$lift.add_Tick({
    $top.TopMost = $false
    $top.TopMost = $true
    if (++$script:lifts -ge 10) { $lift.Stop() }
})
$lift.Start()
Answer ($ask.ShowDialog($top))
"""


def _user32():
    import ctypes
    from ctypes import wintypes

    u = ctypes.WinDLL("user32")
    u.GetForegroundWindow.restype = wintypes.HWND
    for name in ("IsWindowVisible", "IsWindowEnabled"):
        getattr(u, name).argtypes = [wintypes.HWND]
    u.EnableWindow.argtypes = [wintypes.HWND, wintypes.BOOL]
    u.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    u.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    u.each_window = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    u.EnumWindows.argtypes = [u.each_window, wintypes.LPARAM]
    return u


def _discord_window(u):
    """Phoenix's window, the one in front if it has several. None if there is none to be seen."""
    import ctypes

    found = [u.GetForegroundWindow()]  # the click that asks for files was just made there
    u.EnumWindows(u.each_window(lambda h, _: found.append(h) or True), 0)
    name = ctypes.create_unicode_buffer(64)
    for h in found:
        if h and u.IsWindowVisible(h) and u.IsWindowEnabled(h) and u.GetClassNameW(h, name, 64):
            if name.value == "Zed::Window":  # gpui's name for its windows; the old Discord's is another
                return h
    return None


def _wake(u, window, done):
    """While the dialog is open and Phoenix still has the keyboard: a message that does nothing, on which oncord.dll
    hands the keyboard over (hold_typing in windows/oncord_win.c)."""
    while not done.wait(0.1):
        if not u.IsWindowEnabled(window) and u.GetForegroundWindow() == window:
            u.PostMessageW(window, 0, 0, 0)


def _ask_windows(title, many, ending, about, start):
    ps = shutil.which("powershell") or os.path.join(
        os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe"
    )
    window, done = None, threading.Event()
    try:
        u = _user32()
        window = _discord_window(u)
    except (AttributeError, OSError) as e:
        log.warning("open-file window: %s", what(e))
    if window:
        threading.Thread(target=_wake, args=(u, window, done), daemon=True, name="oncord-picker").start()
    try:
        out = _run_script(ps, window, title, many, ending, about, start)
    finally:
        done.set()
        if window:
            u.EnableWindow(window, True)  # the dialog does it, unless it was ended
    return None if out is None else base64.b64decode(out).decode("utf-8").split("\n")


def _run_script(ps, window, title, many, ending, about, start):
    return _run(
        [ps, "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-Command", _PICK_PS],
        env=dict(
            os.environ,
            ONCORD_PICK_TITLE=title,
            ONCORD_PICK_FILTER=f"{about} (*{ending})|*{ending}" if ending else "",
            ONCORD_PICK_FOLDER=start,
            ONCORD_PICK_MANY="1" if many else "",
            ONCORD_PICK_OWNER=str(window or ""),
        ),
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
    )


def _ask_mac(title, many, ending, about, start):
    # title and folder are arguments, never put into the script
    ask = "choose file with prompt heading"
    if ending:
        ask += ' of type {"%s", "public.%s"}' % ((ending[1:],) * 2)
    if start:
        ask += " default location (POSIX file start)"
    script = ["on run {heading, start}", "try", "activate", "end try"]  # else it may open behind Discord
    if many:
        script += [
            f"set picked to {ask} with multiple selections allowed",
            'set found to ""',
            "repeat with one in picked",
            "set found to found & POSIX path of one & linefeed",
            "end repeat",
            "return found",
        ]
    else:
        script += [f"return POSIX path of ({ask})"]
    script += ["end run"]
    return _lines(_run(["osascript", *(part for line in script for part in ("-e", line)), title, start]))


def _ask_linux(title, many, ending, about, start):
    try:
        return _ask_portal(title, many, ending, about, start)
    except (OSError, ValueError, struct.error) as e:
        log.info("open-file window: no portal (%s)", type(e).__name__)
    if shutil.which("zenity"):
        cmd = ["zenity", "--file-selection", f"--title={title}"]
        cmd += ["--multiple", "--separator=\n"] if many else []
        cmd += [f"--filename={start}/"] if start else []
        cmd += [f"--file-filter={about} | *{ending}"] if ending else []
        return _lines(_run(cmd))
    if shutil.which("kdialog"):
        cmd = ["kdialog", "--title", title, "--getopenfilename", start or os.path.expanduser("~")]
        cmd += [f"*{ending}"] if ending else []
        cmd += ["--multiple", "--separate-output"] if many else []
        return _lines(_run(cmd))
    log.warning("open-file window: it needs a desktop portal, zenity or kdialog")
    return None


# Linux: the portal's window, over the few bits of D-Bus that takes. The answer comes as a signal to the connection
# that asked, so a command like "gdbus call" would be gone before it.

PORTAL = ("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop")
_ALIGN = {"y": 1, "g": 1, "v": 1, "n": 2, "q": 2, "b": 4, "i": 4, "u": 4, "s": 4, "o": 4, "a": 4}  # else 8
_NUMBERS = {"y": "B", "n": "h", "q": "H", "b": "I", "i": "i", "u": "I", "x": "q", "t": "Q", "d": "d"}


def _end(sig, at):
    """Where the one complete type at sig[at] ends."""
    if sig[at] == "a":
        return _end(sig, at + 1)
    if sig[at] in "({":
        at += 1
        while sig[at] not in ")}":
            at = _end(sig, at)
    return at + 1


def _put(out, sig, value):
    """Append a value of one complete type to the bytearray out. A variant's value is (type, value)."""
    kind = sig[0]
    out.extend(bytes(-len(out) % _ALIGN.get(kind, 8)))
    if kind in _NUMBERS:
        out.extend(struct.pack("<" + _NUMBERS[kind], value))
    elif kind in "sog":
        raw = value.encode()
        out.extend(struct.pack("<B" if kind == "g" else "<I", len(raw)) + raw + b"\0")
    elif kind == "v":
        _put(out, "g", value[0])
        _put(out, *value)
    elif kind == "a":
        size = len(out)
        out.extend(bytes(4))
        out.extend(bytes(-len(out) % _ALIGN.get(sig[1], 8)))
        first = len(out)
        for item in value.items() if isinstance(value, dict) else value:
            _put(out, sig[1:], item)
        struct.pack_into("<I", out, size, len(out) - first)
    else:
        at = 1
        for item in value:
            end = _end(sig, at)
            _put(out, sig[at:end], item)
            at = end


def _get(raw, at, sig):
    """(the value of one complete type, where it ends). A variant is its bare value, a{..} a dict."""
    kind = sig[0]
    at += -at % _ALIGN.get(kind, 8)
    if kind in _NUMBERS:
        return struct.unpack_from("<" + _NUMBERS[kind], raw, at)[0], at + struct.calcsize(_NUMBERS[kind])
    if kind in "sog":
        (n,) = struct.unpack_from("<B" if kind == "g" else "<I", raw, at)
        at += 1 if kind == "g" else 4
        return raw[at : at + n].decode("utf-8", "surrogateescape"), at + n + 1
    if kind == "v":
        inner, at = _get(raw, at, "g")
        return _get(raw, at, inner)
    if kind == "a":
        (n,) = struct.unpack_from("<I", raw, at)
        at += 4
        at += -at % _ALIGN.get(sig[1], 8)
        items, stop = [], at + n
        if stop > len(raw):
            raise ValueError("a D-Bus array longer than its message")
        while at < stop:
            item, at = _get(raw, at, sig[1:])
            items.append(item)
        return dict(items) if sig[1] == "{" else items, at
    items, part = [], 1
    while sig[part] not in ")}":
        end = _end(sig, part)
        item, at = _get(raw, at, sig[part:end])
        items.append(item)
        part = end
    return tuple(items), at


class _Bus:
    """A connection to the session bus, for calls one after the other."""

    def __init__(self):
        self.end = time.monotonic() + 10
        self.serial = 0
        self.signals = []
        self.sock = socket.socket(socket.AF_UNIX)
        try:
            self.sock.settimeout(10)
            self.sock.connect(self._address())
            self.sock.sendall(b"\0AUTH EXTERNAL " + str(os.getuid()).encode().hex().encode() + b"\r\n")
            line = b""
            while not line.endswith(b"\r\n") and len(line) < 1000:
                line += self._read(1)
            if not line.startswith(b"OK "):
                raise OSError("the session bus refused the login")
            self.sock.sendall(b"BEGIN\r\n")
            self.name = self.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "Hello")[0]
        except BaseException:
            self.sock.close()
            raise

    @staticmethod
    def _address():
        for one in os.environ.get("DBUS_SESSION_BUS_ADDRESS", "").split(";"):
            kind, _, rest = one.partition(":")
            parts = dict(p.partition("=")[::2] for p in rest.split(","))
            if kind == "unix" and "path" in parts:
                return unquote_to_bytes(parts["path"])
            if kind == "unix" and "abstract" in parts:
                return b"\0" + unquote_to_bytes(parts["abstract"])
        return os.path.join(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}", "bus")

    def _read(self, n):
        out = b""
        while len(out) < n:
            left = self.end - time.monotonic()
            if left <= 0:
                raise TimeoutError
            self.sock.settimeout(left)
            got = self.sock.recv(n - len(out))
            if not got:
                raise OSError("the session bus closed")
            out += got
        return out

    def _next(self):
        """(kind, header fields, body) of the next message."""
        head = self._read(16)
        if head[:1] != b"l":
            raise ValueError("a big-endian D-Bus message")
        body, _serial, fields = struct.unpack_from("<III", head, 4)
        if body > 1 << 27 or fields > 1 << 26:
            raise ValueError("a D-Bus message that is too big")
        rest = self._read(fields + -fields % 8 + body)
        fields = dict(_get(head + rest, 12, "a(yv)")[0])
        body, at, values = rest[len(rest) - body :], 0, []
        sig, part = fields.get(8, ""), 0
        while part < len(sig):
            end = _end(sig, part)
            value, at = _get(body, at, sig[part:end])
            values.append(value)
            part = end
        return head[1], fields, values

    def call(self, dest, path, interface, method, sig="", *args):
        """The answer's values. OSError if the other side says no."""
        self.serial += 1
        body = bytearray()
        part = 0
        for value in args:
            end = _end(sig, part)
            _put(body, sig[part:end], value)
            part = end
        fields = [(1, ("o", path)), (2, ("s", interface)), (3, ("s", method)), (6, ("s", dest))]
        fields += [(8, ("g", sig))] if sig else []
        out = bytearray(struct.pack("<cBBBII", b"l", 1, 0, 1, len(body), self.serial))
        _put(out, "a(yv)", fields)
        out.extend(bytes(-len(out) % 8))
        self.sock.sendall(out + body)
        while True:
            kind, fields, values = self._next()
            if kind == 4:
                self.signals.append((fields, values))
            elif fields.get(5) == self.serial and kind == 3:
                raise OSError(f"D-Bus: {fields.get(4)}")
            elif fields.get(5) == self.serial and kind == 2:
                return values

    def signal(self, path, member):
        """Wait for this signal; its values."""
        while True:
            for fields, values in self.signals:
                if fields.get(1) == path and fields.get(3) == member:
                    return values
            self.signals.clear()
            kind, fields, values = self._next()
            if kind == 4:
                self.signals.append((fields, values))


def _ask_portal(title, many, ending, about, start):
    """The files' names as bytes. OSError if there is no portal, or it can't open one."""
    bus = _Bus()
    try:
        # known before the call, so an answer can't be missed. Older portals chose their own path and return it.
        token = "oncord" + secrets.token_hex(8)
        path = f"{PORTAL[1]}/request/{bus.name[1:].replace('.', '_')}/{token}"
        options = {"handle_token": ("s", token), "multiple": ("b", many)}
        if ending:
            options["filters"] = ("a(sa(us))", [(about, [(0, "*" + ending)])])
        if start:
            options["current_folder"] = ("ay", os.fsencode(start) + b"\0")
        rule = "type='signal',interface='org.freedesktop.portal.Request',member='Response'"
        dbus = "org.freedesktop.DBus"
        bus.call(dbus, "/org/freedesktop/DBus", dbus, "AddMatch", "s", rule)
        bus.end = time.monotonic() + 30  # the portal may have to start first
        answer = bus.call(*PORTAL, "org.freedesktop.portal.FileChooser", "OpenFile", "ssa{sv}", "", title, options)
        path = answer[0] if answer else path
        bus.end = time.monotonic() + PICK_TIMEOUT
        try:
            code, results = bus.signal(path, "Response")
        except TimeoutError:
            bus.end = time.monotonic() + 5
            bus.call(PORTAL[0], path, "org.freedesktop.portal.Request", "Close")
            return []
        if code == 1:  # cancelled
            return []
        if code:
            raise OSError("the portal couldn't open its window")
        found = [urlsplit(u) for u in results.get("uris") or []]
        return [unquote_to_bytes(u.path.encode("utf-8", "surrogateescape")) for u in found if u.scheme == "file"]
    finally:
        bus.sock.close()
