# SPDX-License-Identifier: GPL-3.0-or-later
"""Desktop notifications, opening files and links, and the clipboard, on every OS."""

import atexit
import os
import re
import shutil
import signal
import subprocess
import sys
import threading

from host import log_line


def open_path(target):
    target = str(target)
    if os.name == "nt":
        os.startfile(target)  # noqa: S606
    else:
        subprocess.Popen(
            ["open" if sys.platform == "darwin" else "xdg-open", target],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )


def edit_text(path):
    """Open a text file in the editor for its type, else Notepad or TextEdit."""
    path = str(path)
    if os.name != "nt":
        cmd = ["open", "-t", path] if sys.platform == "darwin" else ["xdg-open", path]
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        return
    try:
        os.startfile(path, "edit")  # noqa: S606  (plain opening may show a .css in a browser)
    except OSError:
        subprocess.Popen(["notepad.exe", path])


# A toast needs a registered app id; every Windows has PowerShell's own. The texts come in as environment
# variables and become XML text nodes, so they can't inject anything into the script.
_TOAST_PS = r"""
$ErrorActionPreference = 'Stop'
[void][Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
$x = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$t = $x.GetElementsByTagName('text')
[void]$t.Item(0).AppendChild($x.CreateTextNode($env:ONCORD_TOAST_TITLE))
[void]$t.Item(1).AppendChild($x.CreateTextNode($env:ONCORD_TOAST_TEXT))
$app = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show([Windows.UI.Notifications.ToastNotification]::new($x))
"""


_BUS = "org.freedesktop.Notifications"
_ASK = (
    ("gdbus", "call", "--session", "--timeout=5", f"--dest={_BUS}", "--object-path=/org/freedesktop/Notifications")
    + (f"--method={_BUS}.GetCapabilities",),
    ("busctl", "--user", "--timeout=5", "call", _BUS, "/org/freedesktop/Notifications", _BUS, "GetCapabilities"),
)


def buttons_work():
    """Would desktop_notify's action show as a button? Asks notify-send and the desktop."""
    if not sys.platform.startswith("linux") or not shutil.which("notify-send"):
        return False
    asks = [("notify-send", "--help"), next((a for a in _ASK if shutil.which(a[0])), None)]
    if not asks[1]:
        return False
    try:
        help_, can = (
            subprocess.run(a, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=8).stdout for a in asks
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return "--action" in help_ and re.search(r"['\"]actions['\"]", can) is not None


def desktop_notify(text, title="oncord", action=None):
    """Show a desktop notification without waiting for it. False if it can't.

    action: (label, function) for a button, on Linux only.
    """
    plain = re.sub(r"[*`]", "", text)
    if action and os.name != "nt" and shutil.which("notify-send"):
        threading.Thread(
            target=_notify_send_action, args=(title, plain, action), daemon=True, name="oncord-notify"
        ).start()
        return True
    try:
        if os.name == "nt":
            ps = shutil.which("powershell") or os.path.join(
                os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe"
            )
            env = dict(os.environ, ONCORD_TOAST_TITLE=title, ONCORD_TOAST_TEXT=plain)
            subprocess.Popen(
                [
                    ps,
                    "-NoProfile",
                    "-NonInteractive",
                    "-WindowStyle",
                    "Hidden",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-Command",
                    _TOAST_PS,
                ],
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        elif shutil.which("notify-send"):
            subprocess.Popen(
                ["notify-send", "-a", "oncord", title, plain],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        elif shutil.which("osascript"):  # macOS
            # passed as arguments, never put into the script
            subprocess.Popen(
                [
                    "osascript",
                    "-e",
                    "on run {body, heading}",
                    "-e",
                    "display notification body with title heading",
                    "-e",
                    "end run",
                    plain,
                    title,
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        else:
            return False
        return True
    except OSError:
        return False


_open = []  # notify-send processes whose notification still has its button


@atexit.register
def _close_open():
    """Nobody would answer their buttons any more. (On SIGINT notify-send takes its notification away.)"""
    for p in list(_open):
        p.send_signal(signal.SIGINT)


def _notify_send_action(title, plain, action):
    """notify-send with a button. Blocks until the notification closes. libnotify before 0.7.10 has no
    --action: then a plain notification."""
    label, run = action
    try:
        p = subprocess.Popen(
            ["notify-send", "-a", "oncord", "--wait", "--action", f"go={label}", title, plain],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        _open.append(p)
        try:
            said = p.communicate()[0]
        finally:
            _open.remove(p)
        if p.returncode == 0:
            if said.strip() == "go":
                run()
            return
        if p.returncode < 0:
            return
    except OSError:
        pass
    subprocess.Popen(
        ["notify-send", "-a", "oncord", title, plain],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def copy_text(text):
    """True if it worked; Linux needs wl-copy, xclip or xsel."""
    text = str(text)
    try:
        if sys.platform == "win32":
            return _copy_windows(text)
        if sys.platform == "darwin":
            cmds = [["pbcopy"]]
        else:
            cmds = []
            if os.environ.get("WAYLAND_DISPLAY"):
                cmds.append(["wl-copy"])
            if os.environ.get("DISPLAY"):
                cmds += [["xclip", "-selection", "clipboard"], ["xsel", "--clipboard", "--input"]]
        for cmd in cmds:
            if shutil.which(cmd[0]):
                done = subprocess.run(
                    cmd, input=text.encode("utf-8"), timeout=5, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                )
                if done.returncode == 0:
                    return True
    except Exception as e:
        log_line(f"clipboard: {type(e).__name__}")
    return False


def _copy_windows(text):
    import ctypes
    from ctypes import wintypes

    u, k = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
    k.GlobalAlloc.restype = wintypes.HGLOBAL
    k.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    k.GlobalLock.restype = ctypes.c_void_p
    k.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    k.GlobalFree.argtypes = [wintypes.HGLOBAL]
    u.SetClipboardData.restype = wintypes.HANDLE
    u.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    data = text.encode("utf-16-le") + b"\0\0"
    if not u.OpenClipboard(None):
        return False
    try:
        u.EmptyClipboard()
        h = k.GlobalAlloc(0x0002, len(data))  # GMEM_MOVEABLE
        if not h:
            return False
        p = k.GlobalLock(h)
        ctypes.memmove(p, data, len(data))
        k.GlobalUnlock(h)
        if not u.SetClipboardData(13, h):  # CF_UNICODETEXT; the clipboard owns it now
            k.GlobalFree(h)
            return False
        return True
    finally:
        u.CloseClipboard()
