# SPDX-License-Identifier: GPL-3.0-or-later
"""settings.json. The settings window, the native page and the user all change it, so call settings() each time
instead of keeping a copy."""

import copy
import json
import locale
import shutil
import threading
import time

import paths
from files import retry, write_atomic
from logs import log

CONFIG = paths.config_dir() / "settings.json"


def read_settings(before_mending=None):
    """Raises if the file can't be read or parsed. before_mending(name) is called for a part that has to be dropped."""
    try:
        raw = retry(CONFIG.read_bytes)
    except FileNotFoundError:
        return {"plugins": {}}
    try:
        data = json.loads(raw)
    except UnicodeDecodeError:  # written by an older oncord in Windows' ANSI code page
        data = json.loads(raw.decode(locale.getpreferredencoding(False)))
    if not isinstance(data, dict):
        raise ValueError("it should hold one {...} object")
    for name in ("plugins", "config"):
        if not isinstance(data.get(name, {}), dict):  # changed by hand
            if data[name] and before_mending:
                before_mending(name)
            data[name] = {}
    _last["good"] = copy.deepcopy(data)
    return data


# good: what the file held when it could last be read, None if it never could since oncord started. told: the version of
# the file whose mistake is in the log.
_last = {"good": None, "told": None}
_on_broken = []


def on_broken(fn):
    """Calls fn() once for each version of the file that can't be read."""
    _on_broken.append(fn)
    return fn


def have_good():
    return _last["good"] is not None


def _last_good():
    return copy.deepcopy(_last["good"]) if have_good() else {"plugins": {}}


def _version():
    try:
        st = CONFIG.stat()
        return st.st_mtime_ns, st.st_size, st.st_ino
    except OSError:
        return None


def load_settings():
    """The last good settings while the file is broken, the defaults if there were none. The file stays as it is."""
    try:
        return read_settings()
    except Exception as e:
        version = _version()
        if version is None or version != _last["told"]:
            _last["told"] = version
            using = "the last good settings" if have_good() else "defaults"
            log.error("settings.json is broken (%s), using %s until it's repaired", e, using)
            for fn in _on_broken:
                fn()
        return _last_good()


_write_lock = threading.Lock()


def _broken():
    return CONFIG.with_name("settings.broken.json")


def _keep_copy(name=None):
    if name:
        log.error('settings.json: "%s" should hold {...}: kept as %s, starting that part anew', name, _broken().name)
    if CONFIG.stat().st_size:  # an empty one mustn't replace a copy that holds something
        retry(lambda: shutil.copy2(CONFIG, _broken()))


def edit_settings(change):
    """change(data) edits the dict in place, under a lock. A broken file is kept as settings.broken.json, also if only
    a part is, and the change goes into the last good settings. One that can't be read at all is left alone (OSError)."""
    with _write_lock:
        try:
            data = read_settings(_keep_copy)
        except ValueError as e:
            log.error("settings.json is broken (%s): kept as %s, writing the last good settings", e, _broken().name)
            _keep_copy()
            data = _last_good()
        change(data)
        write_atomic(CONFIG, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        _last["good"] = copy.deepcopy(data)


def save_config(plugin, cfg):
    edit_settings(lambda data: data.setdefault("config", {}).update({plugin: cfg}))


def save_keys(plugin, keys):
    """Changes these and leaves the plugin's others as they are in the file."""

    def change(data):
        table = data.setdefault("config", {})
        old = table.get(plugin)
        table[plugin] = {**(old if isinstance(old, dict) else {}), **keys}

    edit_settings(change)


# Two writes in one clock tick (16 ms on Windows) have the same mtime, so a file changed in the last 2 seconds is
# always re-read.
FRESH = 2 * 10**9
_NEVER = object()
_cache = {"stamp": _NEVER, "data": {"plugins": {}}}
_on_change = []
_read_lock = threading.RLock()  # so a slow reader can't put older settings back


def on_change(fn):
    """Calls fn(data) each time settings() finds different settings."""
    _on_change.append(fn)
    return fn


def settings():
    """The same dict until they change."""
    with _read_lock:
        stamp = _version()
        fresh = stamp is not None and abs(time.time_ns() - stamp[0]) < FRESH
        if stamp != _cache["stamp"] or fresh:
            first = _cache["stamp"] is _NEVER
            _cache["stamp"] = stamp
            data = load_settings()
            if first or data != _cache["data"]:
                _cache["data"] = data
                for fn in _on_change:
                    fn(data)
        return _cache["data"]


def settings_mtime():
    try:
        return CONFIG.stat().st_mtime_ns
    except FileNotFoundError:
        return None


def debug():
    """Logs every request and gateway event name."""
    return bool(settings().get("debug"))
