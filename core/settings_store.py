# SPDX-License-Identifier: GPL-3.0-or-later

import json
import locale
import os
import threading
import time

import paths
from files import retry, write_atomic
from logs import log

CONFIG = paths.config_dir() / "settings.json"


def read_settings():
    try:
        raw = retry(CONFIG.read_bytes)
    except FileNotFoundError:
        return {"plugins": {}}
    try:
        data = json.loads(raw)  # UTF-8
    except UnicodeDecodeError:  # written by an older oncord in Windows' ANSI code page
        data = json.loads(raw.decode(locale.getpreferredencoding(False)))
    if not isinstance(data, dict):
        raise ValueError("it should hold one {...} object")
    return data


def load_settings():
    try:
        return read_settings()
    except Exception as e:
        log.error("settings.json is broken (%s), using defaults", e)
        return {"plugins": {}}


_write_lock = threading.Lock()


def edit_settings(change):
    with _write_lock:
        try:
            data = read_settings()
        except ValueError as e:
            kept = CONFIG.with_name("settings.broken.json")
            log.error("settings.json is broken (%s): kept as %s, starting a new one", e, kept.name)
            retry(lambda: os.replace(CONFIG, kept))
            data = {"plugins": {}}
        change(data)
        write_atomic(CONFIG, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def save_config(plugin, cfg):
    edit_settings(lambda data: data.setdefault("config", {}).update({plugin: cfg}))


FRESH = 2 * 10**9  # nanoseconds
_NEVER = object()
_cache = {"stamp": _NEVER, "data": {"plugins": {}}}
_on_change = []
_read_lock = threading.RLock()  # so a slow reader can't put older settings back


def on_change(fn):
    """Decorator: call fn(data) each time settings() finds different settings."""
    _on_change.append(fn)
    return fn


def settings():
    """The current settings; the same dict until they change."""
    with _read_lock:
        try:
            st = CONFIG.stat()
            stamp = (st.st_mtime_ns, st.st_size, st.st_ino)
        except FileNotFoundError:
            stamp = None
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
    """Is debug logging on (every request and gateway event name)?"""
    return bool(settings().get("debug"))
