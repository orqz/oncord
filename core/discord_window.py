# SPDX-License-Identifier: GPL-3.0-or-later
"""Windows: Phoenix's window, for a window of ours that has to be in front of it.

Windows lets only the program you're using put a window in front; another one's just blinks in the taskbar, topmost or
not. But a window that belongs to Phoenix's always is in front of it."""

import contextlib

# the keys that answer a message box: Tab, Enter, Escape, the arrows, F4 (with Alt it closes)
ANSWERS = {0x09, 0x0D, 0x1B, 0x25, 0x26, 0x27, 0x28, 0x73}


def user32():
    import ctypes
    from ctypes import wintypes

    u = ctypes.WinDLL("user32")
    u.GetForegroundWindow.restype = wintypes.HWND
    for name in ("IsWindowVisible", "IsWindowEnabled", "IsIconic", "IsHungAppWindow"):
        getattr(u, name).argtypes = [wintypes.HWND]
    u.EnableWindow.argtypes = [wintypes.HWND, wintypes.BOOL]
    u.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    u.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    u.MessageBoxW.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT]
    u.hook = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
    u.SetWindowsHookExW.restype = wintypes.HHOOK
    u.SetWindowsHookExW.argtypes = [ctypes.c_int, u.hook, wintypes.HINSTANCE, wintypes.DWORD]
    u.CallNextHookEx.restype = ctypes.c_ssize_t
    u.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
    u.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
    u.message = lambda at: wintypes.MSG.from_address(at)
    u.this_thread = lambda: ctypes.WinDLL("kernel32").GetCurrentThreadId()
    u.each_window = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    u.EnumWindows.argtypes = [u.each_window, wintypes.LPARAM]
    u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    u.program = lambda window: _program(u, window)
    return u


def _program(u, window):
    """The file name of the program this window belongs to, or "" if Windows doesn't say."""
    import ctypes
    from ctypes import wintypes

    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype = wintypes.HANDLE
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    pid = wintypes.DWORD()
    u.GetWindowThreadProcessId(window, ctypes.byref(pid))
    process = k.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not process:
        return ""
    try:
        path, size = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        return path.value.rpartition("\\")[2] if k.QueryFullProcessImageNameW(process, 0, path, size) else ""
    finally:
        k.CloseHandle(process)


def find(u, program=None):
    """Phoenix's window, the one in front if it has several. None if there is none to be seen, or it hangs.
    program: only this one's, such as DiscordCanary.exe, as the normal Discord can be open beside it."""
    import ctypes

    found = [u.GetForegroundWindow()]  # a click that asks for files was just made there
    u.EnumWindows(u.each_window(lambda h, _: found.append(h) or True), 0)
    name = ctypes.create_unicode_buffer(64)
    for h in found:
        if not h or not u.IsWindowVisible(h) or not u.IsWindowEnabled(h) or u.IsIconic(h) or u.IsHungAppWindow(h):
            continue
        # gpui's name for its windows; the old Discord's is another
        if u.GetClassNameW(h, name, 64) and name.value == "Zed::Window":
            if program is None or u.program(h).lower() in ("", program.lower()):
                return h
    return None


def is_typing(message, key):
    if message in (0x100, 0x104):  # WM_KEYDOWN, WM_SYSKEYDOWN
        return key not in ANSWERS
    return 0x100 < message <= 0x109 and message not in (0x101, 0x105)  # the characters; not a key that goes up


@contextlib.contextmanager
def no_typing(u):
    """Message boxes of this thread ignore letters and Space meanwhile. A button like &Yes takes a plain Y, and someone
    may be writing a message when the box opens."""

    def check(code, wparam, lparam):
        if code == 0:  # MSGF_DIALOGBOX: before the box sees the message
            m = u.message(lparam)
            if is_typing(m.message, m.wParam):
                return 1
        return u.CallNextHookEx(None, code, wparam, lparam)

    check = u.hook(check)  # kept until the hook is gone
    hook = u.SetWindowsHookExW(-1, check, None, u.this_thread())  # WH_MSGFILTER
    try:
        yield
    finally:
        if hook:
            u.UnhookWindowsHookEx(hook)


def wake(u, window, done):
    """While our window is open and Phoenix still has the keyboard: a message that does nothing, on which oncord.dll
    hands the keyboard over (hold_typing in windows/oncord_win.c)."""
    while not done.wait(0.1):
        if not u.IsWindowEnabled(window) and u.GetForegroundWindow() == window:
            u.PostMessageW(window, 0, 0, 0)
