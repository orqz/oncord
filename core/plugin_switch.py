# SPDX-License-Identifier: GPL-3.0-or-later
"""Switching plugins on and off, and the restart prompt that may follow."""

import threading
import time

import notices
import oncord_native
import own_guard
import own_plugins
import plugin_info
import plugin_loader
import settings_page
import settings_store
from discord_api import user_context
from logs import log
from plugin_loader import is_enabled
from presence import resend_presence


def set_plugin(name, on):
    with user_context():
        if own_plugins.switch(name, on):
            return
    _switching.append(name)
    try:
        if settings_store.settings().get("plugins", {}).get(name) is not on:  # a shared theme has saved it already
            settings_store.edit_settings(lambda data: data.setdefault("plugins", {}).update({name: on}))
            settings_store.settings()  # so _look() is asked now, and leaves this one to us
        if _known is not None:
            _known[name] = bool(on)
    finally:
        _switching.remove(name)
    _switched(name, bool(on))


def _switched(name, on):
    plugin_loader.resume(name)
    log.info("%s turned %s", name, "on" if on else "off")
    plugin = plugin_loader.find(name)
    if plugin is not None:
        with user_context():
            plugin_loader.call(plugin, "on_switch", on)
    if hasattr(plugin, "on_send"):
        resend_presence()  # it may change your presence


# Switches changed in settings.json itself, by hand or from a backup
SETTLE = 0.5  # seconds: an editor may write the file in parts
_known = None  # NAME -> on, as the plugins were last told
_switching = []  # names set_plugin() is busy with
_looking = threading.Lock()


def _switches(data):
    """The user's own plugins aren't in it: own_plugins looks after them."""
    wanted = data.get("plugins", {})
    return {
        p.NAME: bool(wanted.get(p.NAME, getattr(p, "ENABLED_BY_DEFAULT", False)))
        for p in list(plugin_loader.PLUGINS)
        if not own_guard.is_own(p)
    }


def watch_file():
    global _known
    if _known is None:
        _known = _switches(settings_store.settings())
        settings_store.on_change(_look)
        settings_store.on_broken(_look_broken)
        if not settings_store.have_good():
            tell_broken(at_start=True)


def _look(data):
    if any(_known.get(name) != on and name not in _switching for name, on in _switches(data).items()):
        t = threading.Timer(SETTLE, _tell_plugins)
        t.daemon = True
        t.start()


def _tell_plugins():
    with _looking:
        try:
            now = _switches(settings_store.read_settings())
        except (OSError, ValueError):  # half written or broken: nobody switched anything
            return
        for name, on in now.items():
            if _known.get(name) != on and name not in _switching:
                _known[name] = on
                _switched(name, on)


BROKEN_SETTLE = 3.0  # seconds
_mistake = {"timer": None}


def _look_broken():
    if _mistake["timer"] is not None:
        _mistake["timer"].cancel()
    _mistake["timer"] = t = threading.Timer(BROKEN_SETTLE, tell_broken)
    t.daemon = True
    t.start()


def tell_broken(at_start=False):
    """Tells the user about a mistake in settings.json. Returns the text, or None."""
    try:
        settings_store.read_settings()
        return None
    except OSError:
        return None
    except ValueError as e:
        line = f" (line {e.lineno})" if hasattr(e, "lineno") else ""
    text = f"There's a mistake in settings.json{line}. "
    if settings_store.have_good():
        text += "oncord uses your last settings until it's fixed."
    else:
        text += "oncord started without your settings. Fix it before you switch anything on."
    if notices.DESKTOP_ALERTS:
        notices.later("oncord", text) if at_start else notices.notify(text)
    return text


# hooks that only affect what comes next
LIVE_HOOKS = ("on_command", "on_request", "on_send")
ALL_HOOKS = LIVE_HOOKS + ("on_dispatch", "on_response", "on_cdn")


def restart_needed(name):
    """RESTART_NEEDED decides. Without it: yes for anything beyond LIVE_HOOKS, since Phoenix may have loaded the data
    already, and yes for a plugin without hooks (a native one)."""
    mine = own_plugins.entry(name)
    if mine:
        return mine.restart
    p = plugin_loader.find(name)
    if p is None:
        return False
    if hasattr(p, "RESTART_NEEDED"):
        return bool(p.RESTART_NEEDED)
    hooks = [h for h in ALL_HOOKS if hasattr(p, h)]
    return not hooks or any(h not in LIVE_HOOKS for h in hooks)


# seconds after the last switch; everything switched by then gets one prompt
RESTART_DELAY = 3.0
_restart_prompt = {"before": {}, "timer": None}
_restart_lock = threading.Lock()


def _is_on(name, data):
    mine, plugin = own_plugins.entry(name), plugin_loader.find(name)
    return own_plugins.is_on(mine) if mine else plugin is not None and is_enabled(plugin, data)


def page_flipped(name, now=None):
    if not notices.DESKTOP_ALERTS or not restart_needed(name):
        return
    if now is None:
        now = _is_on(name, settings_store.load_settings())
    with _restart_lock:
        _restart_prompt["before"].setdefault(name, not now)
        if _restart_prompt["timer"] is not None:
            _restart_prompt["timer"].cancel()
        t = threading.Timer(RESTART_DELAY, send_restart_prompt)
        t.daemon = True
        _restart_prompt["timer"] = t
        t.start()


def send_restart_prompt():
    with _restart_lock:
        before = _restart_prompt["before"]
        _restart_prompt.update(before={}, timer=None)
    data = settings_store.load_settings()
    # without those switched back in the meantime
    names = sorted(own_plugins.label(name) for name in before if _is_on(name, data) != before[name])
    if not names:
        return None
    text = f"Restart Discord to apply {notices.listed(names)}."
    if not notices.show_notice("oncord", text, in_app_only=True):
        notices.desktop_notify(text, action=("Restart Discord", settings_page.restart_discord))
    log.info("restart prompt: %s", ", ".join(names))
    return text


_stop_notice = {"names": set(), "timer": None}


def plugin_stopped(name):
    """One notice for all that stop within RESTART_DELAY."""
    if not notices.DESKTOP_ALERTS:
        return
    with _restart_lock:
        _stop_notice["names"].add(name)
        if _stop_notice["timer"] is None:
            _stop_notice["timer"] = t = threading.Timer(RESTART_DELAY, send_stop_notice)
            t.daemon = True
            t.start()


def send_stop_notice():
    with _restart_lock:
        stopped = [n for n in _stop_notice["names"] if plugin_loader.is_stopped(n)]
        _stop_notice.update(names=set(), timer=None)
    if not stopped:
        return None
    oncord_native.write_state()
    own = sorted(own_plugins.label(n) for n in stopped if own_plugins.entry(n))
    names = sorted(own_plugins.label(n) for n in stopped if not own_plugins.entry(n))
    if own:
        off = "is" if len(own) == 1 else "are"
        mine = f"{notices.listed(own, 5)} {off} off after an error. Settings > oncord > Plugins says what went wrong."
        notices.show_notice("Your plugins", mine)
        if not names:
            return mine
    keep = "keeps failing and is" if len(names) == 1 else "keep failing and are"
    text = f"{notices.listed(names, 5)} {keep} off until you restart Discord. The rest works."
    notices.show_notice("oncord", text)
    return text


ASK_AGAIN = 60.0  # seconds in which a second switch is the yes, where there's no question box
_asked = {}  # name -> when


def risk(name):
    mine = own_plugins.entry(name)
    return plugin_info.risk(mine.info if mine else plugin_loader.find(name))


def _agreed():
    return plugin_info.agreed(settings_store.settings())


def agree(name):
    if not risk(name) or name in _agreed():
        return
    settings_store.edit_settings(lambda data: plugin_info.agree(data, name))
    log.info("%s: the risk is agreed to", name)


def risk_rows():
    """[(name, risk, agreed)] of the plugins that have one."""
    names = [p.NAME for p in plugin_loader.PLUGINS if not own_guard.is_own(p)] + own_plugins.names()
    agreed = _agreed()
    return [(name, risk(name), name in agreed) for name in names if risk(name)]


def ask_first(name, on):
    """True: leave it off for now. For Settings -> Connections, which has no question box."""
    if not on or not risk(name) or name in _agreed():
        _asked.pop(name, None)
        return False
    now = time.monotonic()
    if now - _asked.pop(name, -ASK_AGAIN) < ASK_AGAIN:
        agree(name)
        return False
    _asked[name] = now
    text = f"{risk(name)}. It is still off. Switch it on again within a minute if you want it."
    notices.show_notice(f"{own_plugins.label(name)} is risky", text)
    return True


def set_plugin_from_page(name, on):
    """From oncord's page in Discord's settings, which asks about a risk itself."""
    set_plugin(name, on)
    page_flipped(name, bool(on))
