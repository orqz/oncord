# SPDX-License-Identifier: GPL-3.0-or-later
"""Switching plugins on and off, and the restart prompt that may follow."""

import threading

import notices
import plugin_loader
import settings_page
import settings_store
from discord_api import user_context
from logs import log
from plugin_loader import is_enabled
from presence import resend_presence


def set_plugin(name, on):
    settings_store.edit_settings(lambda data: data.setdefault("plugins", {}).update({name: on}))
    log.info("%s turned %s", name, "on" if on else "off")
    plugin = plugin_loader.find(name)
    if plugin is not None:
        with user_context():
            plugin_loader.call(plugin, "on_switch", bool(on))
    if hasattr(plugin, "on_send"):
        resend_presence()  # it may change your presence: apply it now


LIVE_HOOKS = ("on_command", "on_request", "on_send")
ALL_HOOKS = LIVE_HOOKS + ("on_dispatch", "on_response", "on_cdn")


def restart_needed(name):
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


def page_flipped(name, now=None):
    if not notices.DESKTOP_ALERTS or not restart_needed(name):
        return
    if now is None:
        now = is_enabled(plugin_loader.find(name), settings_store.load_settings())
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
    names = sorted(
        plugin_loader.label(p.NAME)
        for p in plugin_loader.PLUGINS
        if p.NAME in before and is_enabled(p, data) != before[p.NAME]
    )
    if not names:
        return None
    text = f"Restart Discord to apply {_listed(names)}."
    if not notices.show_notice("oncord", text, in_app_only=True):
        notices.desktop_notify(text, action=("Restart Discord", settings_page.restart_discord))
    log.info("restart prompt: %s", ", ".join(names))
    return text


def _listed(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def set_plugin_from_page(name, on):
    """Used by oncord's page in Discord's settings."""
    set_plugin(name, on)
    page_flipped(name, bool(on))
