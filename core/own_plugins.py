# SPDX-License-Identifier: GPL-3.0-or-later
"""The user's own plugins: <oncord's settings folder>/plugins/<folder>/plugin.py, which no update touches.

Nothing in there runs by itself. oncord reads a plugin's name and texts without running it, and loads it once the user has
switched it on. Which ones are on is kept by folder in settings.json, {"own_plugins": {"agreed": true, "on": ["my_plugin"]}},
apart from the other plugins' switches: a backup, or a name that was on before, never starts one.
A changed plugin.py loads again by itself. own_guard.py calls what they do.
"""

import ast
import atexit
import importlib.util
import inspect
import os
import re
import sys
import threading
import time
import traceback
import types

import menus
import message_notes
import notices
import oncord_api
import own_guard
import paths
import plugin_info
import plugin_loader
import settings_store
from logs import log, what
from own_guard import Wrong
from presence import resend_presence

TYPE = "Your plugins"  # the Plugins tab groups them under it (preload/ui/page.c)
PART = "~own"  # what the page has to know, as settings of a made-up plugin (core/settings_page.py)
KEY = "own_plugins"  # in settings.json
MOST = 60  # folders
MAX_BYTES = 1024 * 1024
LOAD_SECONDS = 4.0
DESCRIPTION_CHARS = 200
HOOKS = ("on_request", "on_response", "on_dispatch", "on_send", "on_cdn", "on_resend", "on_switch", "on_command")
_TEXTS = ("DESCRIPTION", "LABEL", "HOW", "SETUP")
_NAME = re.compile(r"[A-Za-z0-9_-]{1,40}")
_NAME_LINE = re.compile(r"""^NAME\s*=\s*(["'])([A-Za-z0-9_-]+)\1""", re.M)  # when the file can't be parsed
_TAKEN = ("oncord", "themes")  # names that mean something else in core/


def folder():
    return paths.config_dir() / "plugins"


def open_folder():
    """The folder, made if it isn't there."""
    path = folder()
    path.mkdir(parents=True, exist_ok=True)
    return path


class Entry:
    """What a folder has, read without running it."""

    def __init__(self, name, path, stamp):
        self.folder, self.path, self.stamp = name, path, stamp
        self.key = f"~own/{name}"  # its line's name in native-state.txt: NAME once that's fine
        self.info = types.SimpleNamespace(NAME=name)
        self.source = None
        self.problem = ""  # why it can't run
        self.locked = True  # no switch: it would do nothing
        self.note = ""
        self.restart = False

    @property
    def label(self):
        label = getattr(self.info, "LABEL", None)
        return " ".join((label or plugin_info.split_name(self.info.NAME) or self.folder).split())[:60]


# reading


def _value(node):
    try:
        return ast.literal_eval(node)
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        return None


def _top_names(tree):
    """{name: its value, None if that isn't plain} of a file's top level."""
    found = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            found[node.name] = None
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            found.update((alias.asname or alias.name, None) for alias in node.names)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    found[target.id] = _value(node.value) if node.value else None
                elif isinstance(target, ast.Tuple):  # on_dispatch, on_response = hide_fields("clan")
                    found.update((item.id, None) for item in target.elts if isinstance(item, ast.Name))
    return found


def _read(entry):
    if entry.path.stat().st_size > MAX_BYTES:
        raise Wrong("plugin.py is too big (over 1 MB)")
    try:
        entry.source = importlib.util.decode_source(entry.path.read_bytes())
    except (UnicodeDecodeError, SyntaxError) as error:
        raise Wrong("plugin.py isn't saved as UTF-8") from error
    try:
        names = _top_names(ast.parse(entry.source, str(entry.path)))
    except SyntaxError:
        known = _NAME_LINE.search(entry.source)
        _name(entry, known[2] if known else entry.folder)
        raise
    if "NAME" in names and not isinstance(names["NAME"], str):
        raise Wrong('NAME has to be a plain text, such as NAME = "MyPlugin"')
    _name(entry, names.get("NAME", entry.folder))
    for key in _TEXTS:
        if isinstance(names.get(key), str):
            setattr(entry.info, key, names[key])
    systems = names.get("SYSTEMS")
    if isinstance(systems, (tuple, list)) and plugin_info.THIS_SYSTEM not in systems:
        entry.locked = True
        raise Wrong("Its SYSTEMS leaves this system out")
    if "RESTART_NEEDED" in names:
        entry.restart = bool(names["RESTART_NEEDED"])
    else:
        entry.restart = any(hook in names for hook in ("on_dispatch", "on_response", "on_cdn"))


def _name(entry, name):
    if not _NAME.fullmatch(name):
        raise Wrong("Its NAME can only have letters, digits, - and _, at most 40")
    entry.info.NAME = name
    if plugin_loader.is_ours(name) or name.casefold() in _TAKEN:
        raise Wrong(f"oncord already has a plugin called {name}. Give yours another NAME")
    entry.key, entry.locked = name, False


def _entry(name, path, stamp):
    entry = Entry(name, path / "plugin.py", stamp)
    if path.is_file():
        entry.info.NAME = path.stem
        entry.problem = "Put this file in a folder of its own and call it plugin.py"
        return entry
    native = (path / "native.c").is_file()
    if not entry.path.is_file():
        entry.problem = "native.c can't run from this folder" if native else "There is no plugin.py in this folder"
        return entry
    if native:
        entry.note = "native.c can't run from this folder, only plugin.py does"
    try:
        _read(entry)
    except Exception as error:
        if isinstance(error, OSError):
            entry.problem = "plugin.py couldn't be read"
        else:
            entry.problem = own_guard.describe(error, str(entry.path))
        log.warning("your plugin %s can't be used: %s", name, _full(error))
    return entry


def _full(error):
    """The whole error. Only for reading and loading, when a plugin has seen nothing of Discord's yet."""
    if isinstance(error, Wrong):
        return str(error)
    return "".join(traceback.format_exception(error)).rstrip()


def _children():
    """[(name, path, stamp)] of what counts in the folder, or None if it can't be read. The stamp changes with the
    plugin."""
    found = []
    try:
        for path in sorted(folder().iterdir(), key=lambda p: (p.name.casefold(), p.name)):
            if path.name.startswith((".", "_")) or not (path.is_dir() or path.suffix == ".py"):
                continue
            stamp = [(path / "native.c").is_file()]
            try:
                st = (path / "plugin.py" if path.is_dir() else path).stat()
                stamp += [st.st_mtime_ns, st.st_size, st.st_ino]
            except OSError:
                pass
            found.append((path.name, path, tuple(stamp)))
    except FileNotFoundError:
        return []
    except OSError as error:
        log.warning("your plugins folder: %s", what(error))
        return None
    return found[:MOST]


def _find(children, before):
    """The entries for these children, taking over those that didn't change."""
    known = {e.folder: e for e in before}
    entries, names = [], {}
    for name, path, stamp in children:
        entry = known.get(name)
        if entry is None or entry.stamp != stamp or entry.problem.startswith("Your folder "):
            entry = _entry(name, path, stamp)
        if not entry.locked:
            other = names.setdefault(entry.key.casefold(), name)
            if other != name:
                entry.problem = f"Your folder {other} has a plugin with this NAME too. Give this one another NAME"
                entry.key, entry.locked = f"~own/{name}", True
        entries.append(entry)
    return entries


# which ones are on


def _state(data=None):
    """(did the user agree, the folders switched on)"""
    kept = (settings_store.settings() if data is None else data).get(KEY)
    if not isinstance(kept, dict) or kept.get("agreed") is not True:
        return False, ()
    on = kept.get("on")
    return True, tuple(f for f in on if isinstance(f, str)) if isinstance(on, list) else ()


def agreed():
    return _state()[0]


def allow():
    """The user has read what a plugin can do (the page's button)."""
    settings_store.edit_settings(lambda data: data.update({KEY: {"agreed": True, "on": list(_state(data)[1])}}))
    log.info("your own plugins can be switched on now")


def _set_on(folders, on):
    def change(data):
        known, now = _state(data)
        if known:
            now = [f for f in now if f not in folders] + (list(folders) if on else [])
            data[KEY] = {"agreed": True, "on": now}

    settings_store.edit_settings(change)


# loading

_lock = threading.RLock()  # for all below
_entries = []  # replaced, never changed, so reading it needs no lock
_loaded = {}  # folder -> (its module, the stamp it had)
_failed = {}  # folder -> (the stamp, what went wrong)
_older = {}  # folder -> threads of a copy that isn't used any more
_switched_off = set()  # folders that _too_many_crashes() switched off


def _run_file(entry, module):
    module.__file__, module.NAME = str(entry.path), entry.key
    # not importlib: a .pyc beside the file could be older than a change made in the same second
    exec(compile(entry.source, str(entry.path), "exec", dont_inherit=True), module.__dict__)
    module.NAME = entry.key
    _check(module)


def _check(module):
    for key in _TEXTS:
        if not isinstance(getattr(module, key, None) or "", str):
            raise Wrong(f"{key} has to be a text")
    for hook in HOOKS:
        fn = getattr(module, hook, None)
        if hasattr(module, hook) and not callable(fn):
            raise Wrong(f"{hook} has to be a function")
        if inspect.iscoroutinefunction(fn):
            raise Wrong(f"{hook} can't be async")
    if hasattr(module, "EVENTS"):
        events = module.EVENTS
        if isinstance(events, str):  # ("MESSAGE_CREATE") without a comma is a text
            module.EVENTS = events = (events,)
        if not isinstance(events, (tuple, list, set, frozenset)):
            raise Wrong('EVENTS has to be a list, such as ("MESSAGE_CREATE",)')


def _load(entry):
    """Run plugin.py in a thread, so that one that hangs can't hold up oncord."""
    module = types.ModuleType(own_guard.PREFIX + entry.folder)
    result, done = {}, threading.Event()

    def work():
        try:
            own_guard.timed(LOAD_SECONDS, _run_file, entry, module)
        except BaseException as error:  # also sys.exit()
            result["error"] = error
        done.set()
        if result.get("late"):
            _clear(module, entry.key)

    sys.modules[module.__name__] = module  # dataclasses look there
    threading.Thread(target=work, daemon=True, name=f"oncord-load-{entry.key}").start()
    if not done.wait(LOAD_SECONDS + 1):
        result["late"] = True
        result.setdefault("error", own_guard.TooSlow(LOAD_SECONDS))
    error = result.get("error")
    if error is not None:
        _failed[entry.folder] = entry.stamp, own_guard.describe(error, str(entry.path))
        log.error("your plugin %s could not be loaded: %s", entry.folder, _full(error))
        _clear(module, entry.key)
        return False
    _failed.pop(entry.folder, None)
    plugin_loader.resume(entry.key)
    plugin_loader.own_errors.pop(entry.key, None)
    plugin_loader.add(module, entry.source)
    _loaded[entry.folder] = module, entry.stamp
    log.info("your plugin loaded: %s", entry.folder)
    return True


def _clear(module, name):
    """Take out what it registered."""
    if sys.modules.get(module.__name__) is module:
        del sys.modules[module.__name__]
    menus.remove_plugin(name)
    message_notes.remove_plugin(name)
    oncord_api.palette_layers.pop(name, None)


def _unload(name):
    module = _loaded.pop(name)[0]
    plugin_loader.call(module, "on_switch", False)
    plugin_loader.remove(module)
    plugin_loader.resume(module.NAME)
    plugin_loader.own_errors.pop(module.NAME, None)
    _clear(module, module.NAME)
    left = [t for t in threading.enumerate() if _runs(t, module)]
    if left:
        _older[name] = left
        log.info("a thread of an older copy of your plugin %s still runs", name)
    return hasattr(module, "on_send")


def _runs(thread, module):
    """Does this thread run a function of the plugin's?"""
    fn = getattr(thread, "function", None) or getattr(thread, "_target", None)  # a Timer has the first
    return getattr(fn, "__module__", None) == module.__name__


def sync(starting=False):
    """Read the folder, then load and unload what that and the switches ask for. Returns the entries that changed on
    disk while they were on."""
    global _entries
    with _lock:
        children = _children()
        if children is None:
            return []
        on = _state()[1]
        there = {name for name, _path, _stamp in children}
        gone = [f for f in on if f not in there]
        if gone:  # what comes back under the same name can be something else
            _set_on(gone, False)
        before = {e.folder: e.stamp for e in _entries}
        entries = _find(children, _entries)
        run = {e.folder: e for e in entries if e.folder in on and not e.problem}
        presence = False
        for name in list(_loaded):
            if name not in run or run[name].stamp != _loaded[name][1]:
                presence |= _unload(name)
        for name in list(_failed):
            if name not in run or run[name].stamp != _failed[name][0]:
                del _failed[name]
        for name, entry in run.items():
            if name not in _loaded and name not in _failed and _load(entry):
                module = _loaded[name][0]
                if not starting:
                    plugin_loader.call(module, "on_switch", True)
                presence |= hasattr(module, "on_send")
        _entries = entries
        if presence and not starting:
            resend_presence()
        return [e for e in entries if e.folder in on and before.get(e.folder, e.stamp) != e.stamp]


def entry(name):
    return next((e for e in _entries if e.key == name), None)


def label(name):
    """The name people see for a plugin's NAME, also for a plugin of the user's own that is off."""
    mine = entry(name)
    return mine.label if mine else plugin_loader.label(name)


def is_on(mine):
    return mine.folder in _state()[1] and not mine.locked and not plugin_loader.is_stopped(mine.key)


def switch(name, on):
    """A click on its switch. False if it isn't one of the user's own."""
    mine = entry(name)
    if mine is None:
        return False
    if not agreed() or mine.locked:
        log.warning("your plugin %s can't be switched on yet", mine.folder)
        return True
    with _lock:
        stopped = plugin_loader.is_stopped(name) or mine.folder in _failed
        if on and stopped:  # once more, from the start
            _failed.pop(mine.folder, None)
            if mine.folder in _loaded:
                _unload(mine.folder)
        _switched_off.discard(mine.folder)
        _set_on([mine.folder], on)
        sync()
    log.info("your plugin %s turned %s", mine.folder, "on" if on else "off")
    return True


# the page


def _note(mine):
    """What is wrong with it, in a line."""
    if mine.problem:
        return mine.problem
    if mine.folder in _switched_off:
        return "oncord stopped twice while this was on, so it's off now"
    failed, error = _failed.get(mine.folder), plugin_loader.own_errors.get(mine.key)
    if failed:
        return failed[1]
    if error:
        return f"oncord switched it off. {error}" if plugin_loader.is_stopped(mine.key) else error
    if any(t.is_alive() for t in _older.get(mine.folder, ())):
        return "An older copy of this still runs. Restart Discord to stop it"
    return mine.note


def rows():
    """[(name, description, on)] for the Plugins tab."""
    out = []
    for mine in _entries:
        text = plugin_info.page_description(mine.info)[:DESCRIPTION_CHARS]
        where = "file" if mine.folder.endswith(".py") else "folder"
        out.append((mine.key, text or f"From your {where} {mine.folder}", is_on(mine)))
    return out


def shown():
    """[(name, label, type, needs a restart, partly, kind, note)]: how to show them."""
    ready = agreed()
    return [
        (e.key, e.label, TYPE, e.restart, False, "own" if ready and not e.locked else "locked", _note(e))
        for e in _entries
    ]


def switchable():
    """rows() without those that have no switch, for Settings -> Connections."""
    ready = agreed()
    return [row for row, mine in zip(rows(), list(_entries), strict=False) if ready and not mine.locked]


def page_rows():
    return [(PART, "agreed", "text", "1" if agreed() else "0", "", "", ())]


# at the start


def _starts_file():
    return paths.config_dir() / "own-plugins-starts.txt"


SETTLED = 60.0  # seconds after which a start counts as good


def _too_many_crashes():
    """A plugin can end the whole proxy (os._exit(), a crash in C), and would again at the next start. So starts
    that didn't live for SETTLED seconds are counted, and after two of them all own plugins are switched off."""
    path, me, on = _starts_file(), str(os.getpid()), _state()[1]
    try:
        count, pid = path.read_text(encoding="utf-8").split()
        count = int(count)
    except (OSError, ValueError):
        count, pid = 0, ""
    if pid == me:  # an update loaded oncord again
        return False
    if on and count >= 2:
        _switched_off.update(on)
        _set_on(on, False)
        log.warning("oncord stopped twice soon after its start: your own plugins are off now")
        settled()
        return True
    if on:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{count + 1} {me}\n", encoding="utf-8")
        atexit.register(settled)
    return False


def settled():
    try:
        _starts_file().unlink(missing_ok=True)
    except OSError:
        pass


_seen = {"now": None, "next": None, "errors": None}


def _now():
    return _children(), _state()


def check(changed):
    """Look for changes. A file that is being saved is left alone until it stays the same for a round. changed()
    rewrites the page's files."""
    now, errors = _now(), (dict(plugin_loader.own_errors), [any(t.is_alive() for t in o) for o in _older.values()])
    if now != _seen["now"]:
        if now != _seen["next"]:
            _seen["next"] = now
            return
        _seen["now"] = now
        for mine in sync():
            _tell(mine)
        changed()
    elif errors != _seen["errors"]:
        changed()
    _seen["errors"] = errors


def _tell(mine):
    """Only inside Discord: the user is trying something out."""
    wrong = mine.problem or (_failed.get(mine.folder) or ("", ""))[1]
    text = wrong or "Loaded again"
    if not wrong and mine.restart:
        text += ". Messages and lists that are already open stay as they are until you restart Discord"
    notices.show_notice(mine.label, text, in_app_only=True)


def _watch(changed, interval):
    good = time.monotonic() + SETTLED
    while True:
        time.sleep(interval)
        try:
            check(changed)
        except Exception as error:  # keep the thread alive
            log.warning("your plugins: %s", what(error))
        if good and time.monotonic() > good:
            settled()
            good = None


def start(changed=None, interval=1.0, wait=5.0):
    """Load what is on and watch the folder. Several that hang don't hold up Discord's start: the rest loads after
    `wait` seconds."""
    if changed is None:
        import oncord_native  # as in core/themes.py

        changed = oncord_native.write_state

    def first():
        try:
            _too_many_crashes()
            _seen["now"] = _now()
            sync(starting=True)
        except Exception as error:
            log.warning("your plugins: %s", what(error))
        ready.set()
        changed()
        _watch(changed, interval)

    ready = threading.Event()
    threading.Thread(target=first, daemon=True, name="oncord-own-plugins").start()
    ready.wait(wait)
