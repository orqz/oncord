# SPDX-License-Identifier: GPL-3.0-or-later
"""Tells the user, once per Phoenix version, which of their plugins don't work after a Discord update.
The native side checks at each start what still fits and writes native-fit.txt (docs/native-ipc.md).
"""

import threading

import notices
import oncord_native
import plugin_info
import plugin_loader
import settings_store
import themes
from files import write_atomic
from logs import log

MOST_NAMES = 5  # all a desktop notification has room for; oncord.log has the rest
TITLE = "Discord updated"

_lock = threading.Lock()
_seen = {"pid": None}


def is_off(name):
    """Is this plugin off because its native part doesn't fit the running Phoenix?"""
    fit = oncord_native.fit()
    return bool(fit) and name in fit.off and not getattr(plugin_loader.find(name), "PARTLY_NATIVE", False)


def names_off(fit):
    """What the user has on and doesn't work: what they switched on themselves first."""
    data = settings_store.settings()
    off = [
        p
        for p in plugin_loader.PLUGINS
        if p.NAME in fit.off and plugin_loader.is_enabled(p, data) and not getattr(p, "PARTLY_NATIVE", False)
    ]
    off.sort(key=lambda p: (getattr(p, "ENABLED_BY_DEFAULT", False), plugin_info.label(p)))
    names = [plugin_info.label(p) for p in off]
    if "QuickCSS" in fit.off and themes.enabled():
        names.insert(0, "Themes")
    return names


def text_for(names, page):
    """The notice, or None if there is nothing to say. page: is oncord's page in?"""
    shown = notices.listed(names, MOST_NAMES)
    if page:
        if not names:
            return None
        which = "This oncord plugin is" if len(names) == 1 else "These oncord plugins are"
        return f"{which} off until oncord's next update: {shown}. The rest works."
    if not names:
        return (
            "oncord's page in Settings is off until oncord's next update. Your plugins work. "
            "Until then, switch them in Settings > Connections."
        )
    which = "this plugin" if len(names) == 1 else "these plugins"
    return (
        f"oncord's page in Settings and {which} are off until oncord's next update: {shown}. "
        "The rest works. Until then, switch plugins in Settings > Connections."
    )


def _told_file():
    return oncord_native.DIR / "phoenix-told.txt"


def _told():
    try:
        return _told_file().read_text(encoding="utf-8").strip()
    except (OSError, ValueError):
        return ""


def _tell(version, text):
    with _lock:  # a reconnect can come while the first one still waits for its banner
        if _told() == version:
            return
        # Phoenix may still be starting and can't draw banners yet
        if not notices.show_notice(TITLE, text, wait=5.0):
            return  # nothing could show it: the next connection tries again
        try:
            write_atomic(_told_file(), version + "\n")
        except OSError:
            log.warning("couldn't note that the user knows about Phoenix %s", version)


def on_ready():
    """Returns the notice it shows, or None."""
    fit = oncord_native.fit()
    if fit is None:
        return None
    if _seen["pid"] not in (None, fit.pid):
        plugin_loader.resume()  # Discord was restarted
    new, _seen["pid"] = _seen["pid"] != fit.pid, fit.pid
    if fit.page and not fit.off:
        return None
    names = names_off(fit)
    if new:
        page = "in" if fit.page else "off"
        log.info("Phoenix %s: oncord's page is %s, off: %s", fit.version, page, ", ".join(names) or "nothing you use")
    text = text_for(names, fit.page)
    if text is None or _told() == fit.version or not notices.DESKTOP_ALERTS:
        return None
    threading.Thread(target=_tell, args=(fit.version, text), daemon=True, name="oncord-fit").start()
    return text
