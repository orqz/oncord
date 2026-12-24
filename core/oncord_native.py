# SPDX-License-Identifier: GPL-3.0-or-later
"""The bridge between the proxy and the native oncord page (preload/oncord_native.c).

They trade text files in oncord's config folder (docs/native-ipc.md): the proxy writes what the page shows, the
page appends clicks to native-requests.txt, which a thread here polls and applies through `hooks`.
"""

import os
import threading
import time
from typing import NamedTuple
from urllib.parse import unquote

import paths
from files import write_atomic
from logs import log, what

# The first character of a line in either file says what it is about; without one it's a plugin's switch.
OPTION, SETTING, ABOUT = "@", "%", "#"  # oncord's option, a plugin's setting, About text
BUTTON, MENU_CLICK, PLUGIN_ACTION = "*", "?", "!"  # requests only
# How a plugin is shown is sent as a made-up setting: older native sides skip settings they don't know.
INFO_KEY, INFO_TYPE = "*", "plugin"  # or "own", "locked": core/own_plugins.py shown()

# set by wire() in core/oncord.py
hooks = {
    "plugins": list,  # -> [(name, description, on)]
    "plugin_info": list,  # -> [(name, label, category, restart[, partly[, kind, note]])]
    "set_plugin": lambda name, on: None,
    "options": list,  # -> [(key, label, description, on)]: oncord's own settings
    "set_option": lambda key, on: None,
    "about": list,  # -> [line]: version and update status, for the About tab
    # -> [(plugin, key, type, value, label, description, [(value, label)])]
    "plugin_settings": list,
    "set_plugin_setting": lambda plugin, key, value: None,
    "plugin_action": lambda plugin, command: None,
    "action": lambda name: None,  # a button on the page: "*name"
    "menu_entries": list,  # -> [(plugin, action, label, icon[, menu[, when[, unless[, needs, place]]]])]
    "menu_when_lines": list,  # -> [(plugin, action, menu, id)]: native-menu-when.txt
    "menu_click": lambda plugin, action, a, b, menu="message", target="": None,  # "?..." lines
}

DIR = paths.config_dir()
STATE = DIR / "native-state.txt"
# This proxy's pid, written once native-state.txt is its own. mitmproxy opens the port before it loads the
# addon, so the launchers wait for this file; otherwise Phoenix would first read the old state.
READY = DIR / "native-ready"
ACTIVE = DIR / "native-active"  # the page writes Phoenix's pid here when its hooks are in
FIT_FILE = "native-fit.txt"  # in DIR: what fits the running Phoenix, written at its start
REQUESTS = DIR / "native-requests.txt"
NOTICES = DIR / "native-notices.txt"
MENU_FILE = "native-message-menu.txt"  # beside STATE (menu_path())
WHEN_FILE = "native-menu-when.txt"  # also beside STATE
WHEN_DELAY = 0.5  # seconds; a burst of updates writes once
NOTICES_ACTIVE = DIR / "native-notices-active"  # plugins/in_app_notices/native.c writes Phoenix's pid here
NOTICES_MAX = 64 * 1024  # past this the file starts again
NOTICE_CHARS = 300  # longer texts are cut


class Fit(NamedTuple):
    pid: int
    version: str
    page: bool  # is oncord's page in?
    off: frozenset  # NAMEs of the plugins whose native part doesn't fit


_last_fit = {"fit": None}


def fit():
    """What the running Phoenix said about itself at its start, or None."""
    try:
        first, *off = (DIR / FIT_FILE).read_text(encoding="utf-8").splitlines()
        pid, version, page = first.split("\t")
        now = Fit(int(pid), version, page == "1", frozenset(off))
    except (OSError, ValueError):
        return None
    # a second Discord writes its own and quits: the first one's still counts
    for known in (now, _last_fit["fit"]):
        if known and known.pid > 0 and _running(known.pid):
            _last_fit["fit"] = known
            return known
    return None


def active():
    known = fit()  # surer than a pid in an old native-active, which another program can have by now
    return known.page if known else _alive(ACTIVE)


def notices_active():
    """Is a Phoenix running that draws notices inside itself (InAppNotices)?"""
    known = fit()
    return not (known and "InAppNotices" in known.off) and _alive(NOTICES_ACTIVE)


def plugin_active(name):
    """Does a running Phoenix draw this plugin's native part? native-<name>-active has its pid (0 once it
    can't)."""
    return _alive(DIR / f"native-{name}-active")


def notice(title, body="", wait=0.0):
    """Hand a notice to the Phoenix that draws them. wait: seconds to give one that is still starting.
    False if none does."""
    end = time.monotonic() + wait
    while not notices_active():
        if time.monotonic() >= end:
            return False
        time.sleep(0.25)
    title, body = clean(title)[:NOTICE_CHARS], clean(body)
    if len(body) > NOTICE_CHARS:  # a plugin may pass a whole file
        body = body[: NOTICE_CHARS - 1].rstrip() + "\u2026"
    line = f"{title}\t{body}\n"
    try:
        DIR.mkdir(parents=True, exist_ok=True)
        big = NOTICES.exists() and NOTICES.stat().st_size > NOTICES_MAX
        with open(NOTICES, "w" if big else "a", encoding="utf-8", newline="\n") as f:
            f.write(line)
        return True
    except OSError:
        return False


def trim_notices():
    """Empty native-notices.txt when no Phoenix is reading it. One that starts later reads only new lines."""
    try:
        if not notices_active() and NOTICES.exists() and NOTICES.stat().st_size:
            NOTICES.write_text("", encoding="utf-8")
    except OSError:
        pass


def _alive(path):
    try:
        pid = int(path.read_text(encoding="utf-8").split()[0])
    except (FileNotFoundError, ValueError, IndexError):
        return False
    return pid > 0 and _running(pid)  # 0: written by a Phoenix that gave up


def _running(pid):
    if pid >> 32:  # no system has such pids: a broken file
        return False
    if os.name == "nt":  # os.kill would end the process there
        return _alive_nt(pid)
    try:
        os.kill(pid, 0)
        return True
    except (ProcessLookupError, OverflowError):
        return False
    except PermissionError:  # alive, someone else's
        return True


def _alive_nt(pid):
    import ctypes

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype = ctypes.c_void_p
    h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ctypes.get_last_error() == 5  # access denied: alive, someone else's
    code = ctypes.c_ulong()
    ok = k.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
    k.CloseHandle(ctypes.c_void_p(h))
    return bool(ok) and code.value == 259  # STILL_ACTIVE


def clean(text):
    # one line, no tabs: the C side splits on them
    return " ".join(str(text).split())


def _line(prefix, *fields):
    return prefix + "\t".join(clean(f) for f in fields) + "\n"


def _info_line(name, label, category, restart, partly=False, kind=INFO_TYPE, note=""):
    more = [1 if partly else 0, note] if note else [1] if partly else []
    return _line(SETTING, name, INFO_KEY, kind, label, category, 1 if restart else 0, *more)


_state_lock = threading.Lock()
_state_turn = {"started": 0, "written": 0}


def write_state():
    """native-state.txt: everything the page shows. Several threads call this: what one gathered before a newer call
    began isn't written after it."""
    with _state_lock:
        _state_turn["started"] += 1
        turn = _state_turn["started"]
    lines = [_line("", name, 1 if on else 0, desc) for name, desc, on in hooks["plugins"]()]
    lines += [_line(OPTION, key, 1 if on else 0, label, desc) for key, label, desc, on in hooks["options"]()]
    lines += [_info_line(*shown) for shown in hooks["plugin_info"]()]
    for plugin, key, typ, value, label, desc, choices in hooks["plugin_settings"]():
        shown = (1 if value else 0) if typ == "bool" else value
        lines.append(
            _line(
                SETTING,
                plugin,
                key,
                typ,
                shown,
                label,
                desc,
                "|".join(f"{clean(v)}={clean(name)}" for v, name in choices),
            )
        )
    lines += [_line(ABOUT, line) for line in hooks["about"]()]
    with _state_lock:
        if turn > _state_turn["written"]:
            write_atomic(STATE, "".join(lines))
            _state_turn["written"] = turn
    write_menu()


_menu_written = {"text": None}


def write_menu():
    """native-message-menu.txt: the entries of every menu. Only written when changed: the native side goes
    by its mtime."""
    lines = []
    for entry in hooks["menu_entries"]():
        plugin, action, label, icon = entry[:4]
        menu = entry[4] if len(entry) > 4 else "message"
        when = entry[5] if len(entry) > 5 else ""
        unless = entry[6] if len(entry) > 6 else ""
        needs = entry[7] if len(entry) > 7 else ""
        place = entry[8] if len(entry) > 8 else ""
        fields = [plugin, action, label, icon or ""]
        if needs or place:
            fields += [menu, when if when in ("hide", "show") else "", unless, needs, place]
        elif unless:
            fields += [menu, when if when in ("hide", "show") else "", unless]
        elif when in ("hide", "show"):
            fields += [menu, when]
        elif menu != "message":
            fields.append(menu)
        lines.append("\t".join(clean(x) for x in fields) + "\n")
    text = "".join(lines)
    path = menu_path()
    if text == _menu_written["text"] and path.exists():
        return
    write_atomic(path, text)
    _menu_written["text"] = text


_when_written = {"text": None, "timer": None}
_when_lock = threading.Lock()


def write_when_now():
    """native-menu-when.txt: the entries' when() answers. Written only when it changed."""
    with _when_lock:
        _when_written["timer"] = None
    text = "".join("\t".join(clean(str(x)) for x in line) + "\n" for line in hooks["menu_when_lines"]())
    path = menu_path().with_name(WHEN_FILE)
    if text == _when_written["text"] and path.exists():
        return
    write_atomic(path, text)
    _when_written["text"] = text


def write_when():
    """Call write_when_now() after WHEN_DELAY, once for a burst of updates."""
    with _when_lock:
        if _when_written["timer"] is not None:
            return
        t = threading.Timer(WHEN_DELAY, write_when_now)
        t.daemon = True
        _when_written["timer"] = t
    t.start()


def menu_path():
    """The native side looks for it beside STATE."""
    return STATE.parent / MENU_FILE


def apply_requests():
    """True if anything changed."""
    try:
        # rename first, so a click made meanwhile goes to a new file
        work = REQUESTS.with_suffix(".work")
        REQUESTS.replace(work)
    except FileNotFoundError:
        return False
    names = {name for name, _desc, _on in hooks["plugins"]()}
    options = {key for key, _label, _desc, _on in hooks["options"]()}
    changed = False
    for line in work.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            changed |= _apply(line, names, options)
        except Exception:  # the other lines still count
            log.exception("a click on the oncord page failed")
            changed = True
    work.unlink(missing_ok=True)
    return changed


def _apply(line, names, options):
    """Apply one line of native-requests.txt. True if the state has to be rewritten."""
    kind, fields = line[:1], line[1:].split("\t")
    if kind == SETTING and len(fields) == 3:
        hooks["set_plugin_setting"](*fields)
        return True
    if kind == BUTTON and len(fields) == 1:
        hooks["action"](fields[0].strip())
        return True
    if kind == MENU_CLICK and (
        len(fields) == 4
        or len(fields) == 5
        and fields[4].strip() in ("user", "server", "role", "group", "button", "hover")
    ):
        hooks["menu_click"](*fields[:2], *(f.strip() for f in fields[2:]))
        return False
    if kind == MENU_CLICK and len(fields) == 6 and fields[4] in ("picture", "emoji", "text"):
        hooks["menu_click"](*fields[:2], *(f.strip() for f in fields[2:5]), unquote(fields[5]))
        return False
    if kind == PLUGIN_ACTION and len(fields) == 2:
        hooks["plugin_action"](*fields)
        return True
    name, *value = line.split("\t")
    if value not in (["0"], ["1"]):
        return False
    on = value == ["1"]
    if name in names:
        hooks["set_plugin"](name, on)
        return True
    if kind == OPTION and name[1:] in options:
        hooks["set_option"](name[1:], on)
        return True
    return False


def watch(settings_mtime, interval=0.25):
    """The polling loop; runs forever in a daemon thread."""
    last = None
    while True:
        try:
            changed = apply_requests()
            now = settings_mtime()
            if changed or now != last:
                last = settings_mtime()
                write_state()
        except Exception as e:  # never let the thread die
            log.error("native page bridge: %s", what(e))
        time.sleep(interval)


def start(settings_mtime):
    trim_notices()
    write_state()
    try:
        write_atomic(READY, f"{os.getpid()}\n")
    except OSError:
        pass
    threading.Thread(target=watch, args=(settings_mtime,), daemon=True, name="oncord-native").start()
