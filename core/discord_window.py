# SPDX-License-Identifier: GPL-3.0-or-later
"""Windows: Phoenix's window, for a window of ours that has to be in front of it.

Windows lets only the program you're using put a window in front; another one's just blinks in the taskbar, topmost or
not. But a window that belongs to Phoenix's always is in front of it."""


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


def wake(u, window, done):
    """While our window is open and Phoenix still has the keyboard: a message that does nothing, on which oncord.dll
    hands the keyboard over (hold_typing in windows/oncord_win.c)."""
    while not done.wait(0.1):
        if not u.IsWindowEnabled(window) and u.GetForegroundWindow() == window:
            u.PostMessageW(window, 0, 0, 0)
