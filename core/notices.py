# SPDX-License-Identifier: GPL-3.0-or-later
"""oncord's own notices: banners inside Discord, or desktop notifications."""

import re
import threading
import time
from datetime import datetime

import discord_users
import oncord_guilds
import oncord_native
import paths
import plugin_loader
import role_info
import settings_store
import updater
from desktop import buttons_work, desktop_notify
from logs import log

DESKTOP_ALERTS = paths.background_work()


def show_notice(title, body="", in_app_only=False, wait=0.0):
    """Show a banner inside Discord if the running Phoenix draws them, else a desktop notification. True if
    shown.
    in_app_only: no desktop notification. wait: seconds to give a Phoenix that is still starting.
    """
    if plugin_loader.is_on("InAppNotices") and oncord_native.notice(title, body, wait=wait):
        log.info("in-app notice shown")
        return True
    if in_app_only:
        return False
    return desktop_notify(body or title, title=title if body else "oncord")


# plugins write chat formatting, but a notice is plain text
_FORMATTING = re.compile(r"^```\w*\n?|^> |[*`]", re.M)
_LINK = re.compile(r"<(https?:[^<> ]+)>")
_MENTION = re.compile(r"<(#|@[!&]?)(\d+)>")
_TIME = re.compile(r"<t:(-?\d+)(?::([tTdDfFR]))?>")
_CLOCKS = {
    "t": "{0:%H:%M}",
    "T": "{0:%H:%M:%S}",
    "d": "{0:%d/%m/%Y}",
    "D": "{0.day} {0:%B %Y}",
    "f": "{0.day} {0:%B %Y %H:%M}",
    "F": "{0:%A}, {0.day} {0:%B %Y %H:%M}",
}
_SPANS = (("year", 31536000), ("month", 2592000), ("day", 86400), ("hour", 3600), ("minute", 60), ("second", 1))


def _named(m):
    if m.group(1) == "#":
        name = oncord_guilds.channel_name(m.group(2))
        return f"#{name}" if name else "a channel"
    if m.group(1) == "@&":
        name = (role_info.known(m.group(2)) or {}).get("name")
        return f"@{name}" if name else "a role"
    user = discord_users.known_user(m.group(2)) or {}
    return user.get("global_name") or user.get("username") or "someone"


def _clock(m):
    if m.group(2) == "R":
        return _from_now(round(int(m.group(1)) - time.time()))
    try:
        return _CLOCKS[m.group(2) or "f"].format(datetime.fromtimestamp(int(m.group(1))))
    except (ValueError, OverflowError, OSError):  # not a date
        return m.group()


def _from_now(seconds):
    unit, size = next((s for s in _SPANS if abs(seconds) >= s[1]), _SPANS[-1])
    n = int(abs(seconds) // size)
    span = f"{n} {unit}{'' if n == 1 else 's'}"
    return f"{span} ago" if seconds < 0 else f"in {span}"


def plain(text):
    """text without chat formatting, with links, mentions and times written out."""
    text = _TIME.sub(_clock, text)
    return _MENTION.sub(_named, _LINK.sub(r"\1", _FORMATTING.sub("", text))).strip()


def listed(names, most=None):
    """ "A, B and C", or "A, B and 4 more" past `most` names."""
    if most and len(names) > most:
        names = [*names[:most], f"{len(names) - most} more"]
    return ", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else "".join(names)


def notify(text, button=None, otherwise=""):
    """Show a message from oncord or a plugin (oncord_api.notify).
    button: (label, function). Only a desktop notification can have one, so it is one even with InAppNotices.
    otherwise: added to the text where buttons don't work."""
    if button and DESKTOP_ALERTS and buttons_work():
        return desktop_notify(plain(text), action=button)
    return show_notice("oncord", plain(f"{text} {otherwise}"))


_loaded = {"done": False}
_loaded_lock = threading.Lock()


def _show_loaded(text):
    # READY can come before Phoenix's first frame, when the native side can't draw banners yet
    wait = 5.0 if oncord_native.active() else 0.0
    if not show_notice("oncord", text[len("oncord ") :], in_app_only=True, wait=wait):
        desktop_notify(text)


def loaded_notification():
    """ "oncord vX loaded · N plugins on", at the first READY of this proxy run. Returns the text, or None."""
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
