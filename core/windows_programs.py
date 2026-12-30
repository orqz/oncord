# SPDX-License-Identifier: GPL-3.0-or-later
"""Windows: which programs run, what they have loaded, which ports they listen on, and ending one. Asked of Windows
itself, for windows/oncord.py. Where Windows doesn't say, the answer is None, "" or False."""

import contextlib
import sys

QUERY, TERMINATE = 0x1000, 0x0001  # PROCESS_QUERY_LIMITED_INFORMATION, PROCESS_TERMINATE


def _kernel32():
    import ctypes
    from ctypes import wintypes

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateToolhelp32Snapshot.restype = k.OpenProcess.restype = wintypes.HANDLE
    k.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    for name in ("Process32FirstW", "Process32NextW", "Module32FirstW", "Module32NextW"):
        getattr(k, name).argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(ctypes.c_uint64)] * 4
    k.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]
    k.ProcessIdToSessionId.argtypes = [wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    k.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    return k


def _entries(kind, pid, fields, first, following):
    """What a snapshot lists, or None."""
    import ctypes

    class Entry(ctypes.Structure):
        _fields_ = fields

    k = _kernel32()
    for _ in range(5):
        snapshot = k.CreateToolhelp32Snapshot(kind, pid)
        if snapshot not in (None, ctypes.c_void_p(-1).value):
            break
        if ctypes.get_last_error() != 24:  # ERROR_BAD_LENGTH: the program was just loading something
            return None
    else:
        return None
    found = []
    try:
        entry = Entry(size=ctypes.sizeof(Entry))
        more = getattr(k, first)(snapshot, ctypes.byref(entry))
        while more:
            found.append((entry.pid, getattr(entry, "parent", 0), entry.name.lower()))
            more = getattr(k, following)(snapshot, ctypes.byref(entry))
    finally:
        k.CloseHandle(snapshot)
    return found or None


def _programs():
    """[(process ID, its parent's, name)], or None."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    fields = [  # PROCESSENTRY32W
        ("size", wintypes.DWORD),
        ("usage", wintypes.DWORD),
        ("pid", wintypes.DWORD),
        ("heap", ctypes.c_size_t),
        ("module", wintypes.DWORD),
        ("threads", wintypes.DWORD),
        ("parent", wintypes.DWORD),
        ("priority", wintypes.LONG),
        ("flags", wintypes.DWORD),
        ("name", wintypes.WCHAR * 260),
    ]
    return _entries(2, 0, fields, "Process32FirstW", "Process32NextW")


def _session(pid):
    import ctypes
    from ctypes import wintypes

    session = wintypes.DWORD()
    return session.value if _kernel32().ProcessIdToSessionId(pid, ctypes.byref(session)) else None


def running(name):
    """The process IDs of the programs called name. Only of whoever is signed in here, as another user can have
    Discord and oncord open too."""
    programs = _programs()
    if programs is None:
        return None
    pids = {pid for pid, _parent, called in programs if called == name.lower()}
    if not pids:
        return pids
    import os

    ours = _session(os.getpid())
    return {pid for pid in pids if ours is None or _session(pid) == ours}


def loads(pid, dlls):
    """Has this program one of the DLLs loaded? Also one that was renamed since."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes

    fields = [  # MODULEENTRY32W
        ("size", wintypes.DWORD),
        ("module", wintypes.DWORD),
        ("pid", wintypes.DWORD),
        ("usage", wintypes.DWORD),
        ("usage_here", wintypes.DWORD),
        ("base", ctypes.c_void_p),
        ("base_size", wintypes.DWORD),
        ("handle", wintypes.HMODULE),
        ("name", wintypes.WCHAR * 256),
        ("path", wintypes.WCHAR * 260),
    ]
    modules = _entries(8, pid, fields, "Module32FirstW", "Module32NextW")  # TH32CS_SNAPMODULE
    return any(name in dlls for _pid, _parent, name in modules or ())


@contextlib.contextmanager
def _opened(k, pid, rights):
    """While it's open, no other program gets its number."""
    process = k.OpenProcess(rights, False, pid)
    try:
        yield process
    finally:
        if process:
            k.CloseHandle(process)


def _path(k, process):
    import ctypes
    from ctypes import wintypes

    path, size = ctypes.create_unicode_buffer(32768), wintypes.DWORD(32768)
    return path.value if process and k.QueryFullProcessImageNameW(process, 0, path, ctypes.byref(size)) else ""


def end(pid, is_it):
    """Ends the program if is_it(the full path of its file) says so."""
    if sys.platform != "win32":
        return False
    k = _kernel32()
    with _opened(k, pid, QUERY | TERMINATE) as process:
        return bool(process and is_it(_path(k, process)) and k.TerminateProcess(process, 1))


def path(pid):
    if sys.platform != "win32":
        return ""
    k = _kernel32()
    with _opened(k, pid, QUERY) as process:
        return _path(k, process)


def end_child(parent, name):
    """Ends the program called name that parent, a Popen that has ended, had started. No other one: somebody can have
    opened Discord meanwhile. False if Windows doesn't say which it is; then nothing is ended."""
    programs = _programs()
    if programs is None:
        return False
    import ctypes

    k = _kernel32()

    def since(process):
        times = [ctypes.c_uint64() for _ in range(4)]
        return times[0].value if k.GetProcessTimes(process, *map(ctypes.byref, times)) else 0

    began, sure = since(int(parent._handle)), True
    for pid, its_parent, called in programs:
        if its_parent != parent.pid or called != name.lower():
            continue
        with _opened(k, pid, QUERY | TERMINATE) as process:
            born = since(process) if process else 0
            if not (began and born):
                sure = False
            elif born >= began:  # an older one's parent had the same number once
                sure = bool(k.TerminateProcess(process, 1)) and sure
    return sure


def listening_ports(pids):
    """The ports of 127.0.0.1 on which these programs listen, or None."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    ask = ctypes.WinDLL("iphlpapi").GetExtendedTcpTable
    ask.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(wintypes.DWORD),
        wintypes.BOOL,
        wintypes.ULONG,
        ctypes.c_int,
        wintypes.ULONG,
    ]
    size = wintypes.DWORD(0)
    table = None
    for _ in range(5):  # it can grow between two calls
        said = ask(table, ctypes.byref(size), False, 2, 3, 0)  # AF_INET, TCP_TABLE_OWNER_PID_LISTENER
        if said == 0 and table is not None:
            return _ports(table, pids)
        if said not in (0, 122):  # ERROR_INSUFFICIENT_BUFFER
            return None
        size.value += 1024
        table = (ctypes.c_uint32 * (size.value // 4 + 1))()
    return None


def _ports(table, pids):
    """MIB_TCPTABLE_OWNER_PID: how many, then state, address, port, address, port, process ID of each."""
    rows = (table[1 + 6 * i : 7 + 6 * i] for i in range(table[0]))
    here = int.from_bytes(bytes((127, 0, 0, 1)), sys.byteorder)
    return {
        int.from_bytes((row[2] & 0xFFFF).to_bytes(2, sys.byteorder), "big")
        for row in rows
        if row[1] == here and row[5] in pids
    }
