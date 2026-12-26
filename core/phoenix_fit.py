# SPDX-License-Identifier: GPL-3.0-or-later
"""Tells the user, once per Phoenix version, which of their plugins don't work after a Discord update (native-fit.txt
says so)."""

import threading

import discord_installs
import launcher
import notices
import oncord_native
import plugin_info
import plugin_loader
import settings_store
import themes
from files import write_atomic
from logs import log

MOST_NAMES = 5  # all a desktop notification has room for
TITLE = "Discord updated"
ROWS = " without rows"  # after a version in phoenix-told.txt: told that Settings has no way to oncord's page
AGAIN = "oncord wasn't ready for the new version in time. Restart Discord once and it's back."
CANARY = "canary"  # in phoenix-told.txt: told about Discord Canary, whatever its version

_lock = threading.Lock()
_seen = {"pid": None}


def is_off(name):
    """Because its native part doesn't fit the running Phoenix."""
    fit = oncord_native.fit()
    return bool(fit) and name in fit.off and not getattr(plugin_loader.find(name), "PARTLY_NATIVE", False)


def names_off(fit):
    """What the user switched on themselves comes first."""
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
    """None if there is nothing to say. page: is oncord's page in?"""
    shown = notices.listed(names, MOST_NAMES)
    if page:
        if not names:
            return None
        which = "This oncord plugin is" if len(names) == 1 else "These oncord plugins are"
        return f"{which} off until oncord's next update: {shown}. The rest works."
    # the way to the plugins first: Windows cuts a long notification off
    how = "oncord still runs. Until its next update, switch plugins in Settings > Connected Apps."
    if not names:
        return how + " oncord's own page is off."
    return f"{how} Off until then: oncord's own page, {shown}."


def in_canary():
    """Canary changes almost every day: the notice about it comes once, not after each update."""
    before = discord_installs.recorded(launcher.manifest_path())
    return discord_installs.used(before) == discord_installs.CANARY


def text_in_canary(names, page):
    how = "Not everything of oncord works in Discord Canary."
    if not page:
        how += " Switch plugins in Settings > Connected Apps."
    off = ([] if page else ["oncord's own page"]) + names
    return f"{how} Off here: {notices.listed(off, MOST_NAMES)}." if off else None


def _told_file():
    return oncord_native.DIR / "phoenix-told.txt"


def _told():
    try:
        return _told_file().read_text(encoding="utf-8").strip()
    except (OSError, ValueError):
        return ""


def _tell(version, text, title=TITLE, about=""):
    with _lock:  # a reconnect can come while the first one still waits for its banner
        told = _told().splitlines()
        if version + about in told:
            return
        # Phoenix may still be starting
        if not notices.show_notice(title, text, wait=5.0):
            return  # the next connection tries again
        try:
            same = [line for line in told if line in (version, version + ROWS, CANARY)]
            write_atomic(_told_file(), "\n".join([*same, version + about]) + "\n")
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
    if in_canary():
        what = (CANARY, text_in_canary(names, fit.page), "Discord Canary")
    else:
        what = (fit.version, text_for(names, fit.page), TITLE)
    if fit.again:  # said at every such start, and noted nowhere: what's off for longer comes after the restart
        if not new or not notices.DESKTOP_ALERTS:
            return None
        threading.Thread(target=notices.show_notice, args=(TITLE, AGAIN), daemon=True, name="oncord-fit").start()
        return AGAIN
    text, told = what[1], _told().splitlines()
    if text is None or what[0] in told or not notices.DESKTOP_ALERTS:
        return None
    if not fit.page and fit.version + ROWS in told:
        return None
    threading.Thread(target=_tell, args=what, daemon=True, name="oncord-fit").start()
    return text


def rows_missing(why):
    """Settings was opened without oncord's rows, though everything fitted at the start. Returns the notice it shows,
    or None."""
    fit = oncord_native.fit()
    if fit is None:
        return None
    log.warning("Phoenix %s: Settings was opened, but oncord's rows couldn't be added: %s", fit.version, why)
    if in_canary():
        what = (CANARY, text_in_canary(names_off(fit), False), "Discord Canary")
    else:
        what = (fit.version, text_for(names_off(fit), False), "oncord", ROWS)
    if "".join((what[0], *what[3:])) in _told().splitlines() or not notices.DESKTOP_ALERTS:
        return None
    text = what[1]
    threading.Thread(target=_tell, args=what, daemon=True, name="oncord-fit").start()
    return text
