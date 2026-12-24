# SPDX-License-Identifier: GPL-3.0-or-later
"""Switching plugins on and off, and the restart prompt that may follow."""

import threading

import notices
import oncord_native
import own_plugins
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
    plugin_loader.resume(name)
    settings_store.edit_settings(lambda data: data.setdefault("plugins", {}).update({name: on}))
    log.info("%s turned %s", name, "on" if on else "off")
    plugin = plugin_loader.find(name)
    if plugin is not None:
        with user_context():
            plugin_loader.call(plugin, "on_switch", bool(on))
    if hasattr(plugin, "on_send"):
        resend_presence()  # it may change your presence: apply it now


# Hooks that only affect what comes next: a plugin with only these works the moment it's switched (set_plugin
# resends your presence for on_send).
LIVE_HOOKS = ("on_command", "on_request", "on_send")
ALL_HOOKS = LIVE_HOOKS + ("on_dispatch", "on_response", "on_cdn")


def restart_needed(name):
    """Does switching this plugin need a Discord restart to fully apply?

    RESTART_NEEDED in the plugin decides. Without it: yes for anything beyond LIVE_HOOKS, since Phoenix may have loaded
    the events, answers or images already, and yes for a plugin without hooks (a native one).
    """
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
    """Schedule the restart prompt if this plugin needs one."""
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
    # skip the ones that were switched back in the meantime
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
    """plugin_loader stopped a failing plugin: one notice for all that stop within RESTART_DELAY."""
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
    oncord_native.write_state()  # the page shows them as off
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


def set_plugin_from_page(name, on):
    """Used by oncord's page in Discord's settings."""
    set_plugin(name, on)
    page_flipped(name, bool(on))
