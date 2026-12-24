# SPDX-License-Identifier: GPL-3.0-or-later
"""Loads the plugins once, when the proxy starts, knows which ones are on, and calls them. Whether one is
on is checked for each request and event, so switching works while Discord is running."""

import importlib.util
import sys
import time
from collections import deque

import data_shapes
import own_guard
import plugin_files
import plugin_info
import settings_store
from event_filter import EventFilter
from logs import log, what, where
from paths import ROOT

_READS_DATA = ("on_dispatch", "on_response", "on_resend")  # their last argument is Discord's data
_filters = {}  # plugin -> its EventFilter
_ours = set()  # the names of oncord's own plugins, lower case, also of those not for this system


def load_plugins():
    plugins = []
    found, left_out = plugin_files.find_plugins(ROOT / "plugins")
    if left_out:
        log.warning("left over from an older oncord, not loaded: %s", ", ".join(left_out))
    for name, path in found:
        spec = importlib.util.spec_from_file_location(f"oncord_plugin_{name}", path)
        mod = importlib.util.module_from_spec(spec)
        try:
            source = path.read_text(encoding="utf-8")
            spec.loader.exec_module(mod)
        except Exception:
            log.exception("could not load the plugin %s", name)
            _ours.add(name.casefold())
            continue
        if not hasattr(mod, "NAME"):
            mod.NAME = name
        _ours.add(mod.NAME.casefold())
        if not plugin_info.works_here(mod):
            log.info("plugin not loaded: %s (not on %s)", mod.NAME, plugin_info.THIS_SYSTEM)
            continue
        sys.modules[spec.name] = mod  # so other plugins can use its helpers
        plugins.append(mod)
        _filters[mod] = EventFilter(mod, source)
        log.info("plugin loaded: %s - %s", mod.NAME, getattr(mod, "DESCRIPTION", ""))
    return plugins


PLUGINS = load_plugins()


def is_ours(name):
    """Is this the name of a plugin that comes with oncord, however it's written?"""
    return name.casefold() in _ours


def add(plugin, source):
    """Put a plugin of the user's own behind the others (core/own_plugins.py)."""
    _filters[plugin] = EventFilter(plugin, source)
    PLUGINS.append(plugin)
    _changes["count"] += 1


def remove(plugin):
    PLUGINS[:] = [p for p in PLUGINS if p is not plugin]
    _filters.pop(plugin, None)
    _changes["count"] += 1


_changes = {"count": 0}  # add() and remove() calls


def find(name):
    return next((p for p in PLUGINS if p.NAME == name), None)


def label(name):
    """The name people see for a plugin's NAME."""
    p = find(name)
    return plugin_info.label(p) if p else name


def call(plugin, fn, *args):
    """Call a plugin's function if it has it. A crash is logged and returns None."""
    f = getattr(plugin, fn, None)
    if f is None:
        return None
    if own_guard.is_own(plugin):
        return own_guard.run(fn, f, args, lambda hook, error: own_crashed(plugin, hook, error))
    try:
        return f(*args)
    except Exception as error:
        wrong = data_shapes.misfit(args[-1]) if fn in _READS_DATA else None
        if wrong:
            log.info(
                "plugin %s ignored %s: %s (%s)", getattr(plugin, "NAME", plugin), _source(args[0]), wrong, what(error)
            )
        else:
            log.exception("plugin %s crashed in %s", getattr(plugin, "NAME", plugin), fn)
        failed(plugin)
        return None


# Discord may change what a plugin reads, and it then fails at every event: this many errors in this many
# seconds switch it off until Discord restarts or the user switches it again.
MOST_ERRORS, ERROR_TIME = 20, 300
_errors = {}  # NAME -> the times of its last errors
_stopped = frozenset()
hooks = {"stopped": lambda name: None}  # set by wire() in core/oncord.py


def failed(plugin, at_once=False):
    """Count an error of this plugin, and stop it if there are too many. at_once: this one is enough."""
    global _stopped
    name, now = getattr(plugin, "NAME", None), time.monotonic()
    if name is None or name in _stopped:
        return
    times = _errors.setdefault(name, deque(maxlen=MOST_ERRORS))
    times.append(now)
    if at_once or (len(times) == MOST_ERRORS and now - times[0] < ERROR_TIME):
        _stopped |= {name}
        log.warning("plugin %s failed %d times, off until Discord restarts", name, len(times))
        hooks["stopped"](name)


own_errors = {}  # NAME of a plugin of the user's own -> its last error in one line, for the Plugins tab


def own_crashed(plugin, hook, error):
    log.error("your plugin %s crashed in %s", plugin.NAME, hook, exc_info=error)
    own_errors[plugin.NAME] = own_guard.describe(error, plugin.__file__, hook)
    failed(plugin, at_once=isinstance(error, own_guard.TooSlow))


def guarded(name, what, fn):
    """fn as it is for oncord's plugins. For the user's own, one whose errors count and that returns None then."""
    if fn is None or is_ours(name):
        return fn

    def run(*args):
        plugin = find(name)
        if plugin is None or not own_guard.is_own(plugin):
            return fn(*args)
        try:
            # a click's handler runs in a thread and may take its time
            return own_guard.timed(120 if what == "a menu entry" else own_guard.HOOK_SECONDS, fn, *args)
        except BaseException as error:
            own_crashed(plugin, what, error)
            return None

    return run


def is_stopped(name):
    return name in _stopped


def resume(name=None):
    """Let a stopped plugin (or all of them) run again."""
    global _stopped
    _stopped = _stopped - {name} if name else frozenset()
    for known in [name] if name else list(_errors):
        _errors.pop(known, None)


def _source(source):
    """The event's name, or the request's path, for the log."""
    return source if isinstance(source, str) else where(getattr(source, "oncord_path", "an answer"))


def is_enabled(plugin, data):
    if own_guard.is_own(plugin):  # loaded only while it's on
        return plugin.NAME not in _stopped
    return plugin.NAME not in _stopped and bool(
        data.get("plugins", {}).get(plugin.NAME, getattr(plugin, "ENABLED_BY_DEFAULT", False))
    )


def is_on(name):
    data = settings_store.settings()
    return any(p.NAME == name and is_enabled(p, data) for p in PLUGINS)


class ActivePlugins:
    """The plugins that are on for one version of the settings, and which of them have a hook or want an
    event."""

    def __init__(self, data):
        self.made_for = self._version(data)
        self.data = data  # keeps its id() from being reused
        self.plugins = [p for p in PLUGINS if is_enabled(p, data)]
        self._hooks = {}
        self._events = {}

    @staticmethod
    def _version(data):
        return id(data), len(PLUGINS), _changes["count"], _stopped

    def fits(self, data):
        return self.made_for == self._version(data)

    def with_hook(self, fn):
        if fn not in self._hooks:
            having = [p for p in self.plugins if hasattr(p, fn)]
            order = lambda p: getattr(p, "RUN_LAST", False) - getattr(p, "RUN_FIRST", False)  # noqa: E731
            self._hooks[fn] = sorted(having, key=order)
        return self._hooks[fn]

    def for_event(self, event):
        """The plugins whose on_dispatch may do something with this event."""
        if not isinstance(event, str):
            return []  # malformed: Discord's events have a name
        if event not in self._events:
            self._events[event] = [
                p for p in self.with_hook("on_dispatch") if p not in _filters or _filters[p].wants(event)
            ]
        return self._events[event]


_active = ActivePlugins({})


def active():
    """Rebuilt only when the settings changed."""
    global _active
    data = settings_store.settings()
    current = _active
    if not current.fits(data):
        current = _active = ActivePlugins(data)
    return current


def active_plugins():
    return list(active().plugins)


@settings_store.on_change
def _log_active(data):
    on = [p.NAME for p in PLUGINS if is_enabled(p, data)]
    log.info("settings loaded, plugins on: %s", ", ".join(on) or "none")
