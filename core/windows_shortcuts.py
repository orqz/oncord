# SPDX-License-Identifier: GPL-3.0-or-later
"""Windows: reads and writes shortcuts (.lnk) through Windows' own IShellLink, for core/launcher.py."""

import contextlib
import uuid

SHELL_LINK = "00021401-0000-0000-C000-000000000046"
SHELL_LINK_W = "000214F9-0000-0000-C000-000000000046"
PERSIST_FILE = "0000010B-0000-0000-C000-000000000046"
TEXT = 4096  # the longest that is read
# places in the interfaces' tables of functions (shobjidl_core.h, objidl.h)
QUERY_INTERFACE, RELEASE = 0, 2
GET_PATH, SET_DESCRIPTION, GET_FOLDER, SET_FOLDER, GET_ARGUMENTS, SET_ARGUMENTS = 3, 7, 8, 9, 10, 11
SET_SHOW, GET_ICON, SET_ICON, SET_PATH = 15, 16, 17, 20
LOAD, SAVE = 5, 6
MINIMIZED = 7  # SW_SHOWMINNOACTIVE


def _call(this, place, types=(), *args):
    """An error raises OSError."""
    import ctypes

    table = ctypes.cast(this, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    return ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *types)(table[place])(this, *args)


def _release(this):
    import ctypes

    table = ctypes.cast(this, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(table[RELEASE])(this)


@contextlib.contextmanager
def _link():
    """(IShellLinkW, IPersistFile) of a new shortcut."""
    import ctypes

    ole, pointer = ctypes.WinDLL("ole32"), ctypes.c_void_p
    ole.CoCreateInstance.restype = ctypes.HRESULT
    ole.CoCreateInstance.argtypes = [ctypes.c_char_p, pointer, ctypes.c_ulong, ctypes.c_char_p, pointer]

    def guid(text):
        return uuid.UUID(text).bytes_le

    ole.CoInitializeEx.restype = ctypes.c_long
    ole.CoInitializeEx.argtypes = [pointer, ctypes.c_ulong]
    begun = ole.CoInitializeEx(None, 2) >= 0  # COINIT_APARTMENTTHREADED. Else this thread has it already
    link, file = pointer(), pointer()
    try:
        # CLSCTX_INPROC_SERVER
        ole.CoCreateInstance(guid(SHELL_LINK), None, 1, guid(SHELL_LINK_W), ctypes.byref(link))
        _call(link, QUERY_INTERFACE, (ctypes.c_char_p, pointer), guid(PERSIST_FILE), ctypes.byref(file))
        yield link, file
    finally:
        for this in (file, link):
            if this:
                _release(this)
        if begun:
            ole.CoUninitialize()


def read(path):
    import ctypes

    text, number = ctypes.c_wchar_p, ctypes.c_int

    def ask(place, *more):
        out = ctypes.create_unicode_buffer(TEXT)
        types, values = [kind for kind, _ in more], [value for _, value in more]
        _call(link, place, (text, number, *types), out, TEXT, *values)
        return out.value

    with _link() as (link, file):
        _call(file, LOAD, (text, ctypes.c_ulong), str(path), 0)
        icon = number()
        return {
            "target": ask(GET_PATH, (ctypes.c_void_p, None), (ctypes.c_ulong, 0)),
            "args": ask(GET_ARGUMENTS),
            "icon": f"{ask(GET_ICON, (ctypes.c_void_p, ctypes.byref(icon)))},{icon.value}",
            "workdir": ask(GET_FOLDER),
        }


def write(path, target, args, icon, workdir):
    """What else a shortcut already has stays in it, like the ID by which the taskbar knows Discord."""
    import ctypes

    text, number = ctypes.c_wchar_p, ctypes.c_int
    icon_file, _, index = icon.rpartition(",")
    with _link() as (link, file):
        with contextlib.suppress(OSError):  # there is none yet
            _call(file, LOAD, (text, ctypes.c_ulong), str(path), 2)  # STGM_READWRITE
        _call(link, SET_PATH, (text,), target)
        _call(link, SET_ARGUMENTS, (text,), args)
        _call(link, SET_ICON, (text, number), icon_file, int(index))
        _call(link, SET_FOLDER, (text,), workdir)
        _call(link, SET_DESCRIPTION, (text,), "Discord with oncord")
        _call(link, SET_SHOW, (number,), MINIMIZED)
        _call(file, SAVE, (text, number), str(path), True)
