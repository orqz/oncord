# SPDX-License-Identifier: GPL-3.0-or-later
"""oncord's own notices: banners inside Discord, or desktop notifications."""

import re
import threading

import discord_users
import oncord_guilds
import oncord_native
import paths
import plugin_loader
import settings_store
import updater
from desktop import desktop_notify
from logs import log

DESKTOP_ALERTS = paths.background_work()


def show_notice(title, body="", in_app_only=False, wait=0.0):
    if plugin_loader.is_on("InAppNotices") and oncord_native.notice(title, body, wait=wait):
        log.info("in-app notice: %s: %s", title, body)
        return True
    if in_app_only:
        return False
    return desktop_notify(body or title, title=title if body else "oncord")


_FORMATTING = re.compile(r"^```\w*\n?|^> |[*`]", re.M)
_LINK = re.compile(r"<(https?:[^<> ]+)>")
_MENTION = re.compile(r"<(#|@!?)(\d+)>")


def _named(m):
    if m.group(1) == "#":
        name = oncord_guilds.channel_name(m.group(2))
        return f"#{name}" if name else "a channel"
    user = discord_users.known_user(m.group(2)) or {}
    return user.get("global_name") or user.get("username") or "someone"


def plain(text):
    return _MENTION.sub(_named, _LINK.sub(r"\1", _FORMATTING.sub("", text))).strip()


def notify(text):
    """Show a message from oncord or a plugin (oncord_api.notify)."""
    return show_notice("oncord", plain(text))


_loaded = {"done": False}
_loaded_lock = threading.Lock()


def _show_loaded(text):
    wait = 5.0 if oncord_native.active() else 0.0
    if not show_notice("oncord", text[len("oncord ") :], in_app_only=True, wait=wait):
        desktop_notify(text)


def loaded_notification():
    with _loaded_lock:
        if _loaded["done"]:
            return None
        _loaded["done"] = True
    data = settings_store.settings()
    if not DESKTOP_ALERTS or not data.get("load_notification", True):
        return None
    n = sum(1 for p in plugin_loader.PLUGINS if plugin_loader.is_enabled(p, data))
    text = "oncord v{} loaded · {} plugin{} on".format(updater.current_version(), n, "" if n == 1 else "s")
    threading.Thread(target=_show_loaded, args=(text,), daemon=True, name="oncord-loaded").start()
    log.info("%s", text)
    return text
