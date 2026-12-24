# SPDX-License-Identifier: GPL-3.0-or-later
"""Passes the user's actions (settings, native panel buttons, menu clicks) on to plugins, in
discord_api.user_context, so their requests may change things."""

import menus
import own_guard
import plugin_loader
from discord_api import user_context
from logs import log
from plugin_settings import PluginSettings


def plugin_settings(plugin):
    s = getattr(plugin, "SETTINGS", None)
    return s if isinstance(s, PluginSettings) else None


def plugin_command(name, args):
    """A click on a plugin's native panel."""
    with user_context():
        return plugin_loader.call(plugin_loader.find(name), "on_command", args)


def plugin_setting_rows():
    """For the native page: [(plugin, key, type, value, label, description, [(value, label)])]."""
    rows = []
    for p in plugin_loader.PLUGINS:
        read = plugin_loader.guarded(p.NAME, "SETTINGS", _rows_of) if own_guard.is_own(p) else _rows_of
        rows += read(p) or ()
    return rows


def _rows_of(p):
    s, rows = plugin_settings(p), []
    for key, d, value in s.items() if s else ():
        kind = "select" if d["type"] == "button" else d["type"]  # to the page: choices, none of them chosen
        options = [(v, name) for v, name in s.options(d)]
        rows.append((p.NAME, key, kind, value, d.get("label", key), d.get("description", ""), options))
    return rows


def set_plugin_setting(name, key, value):
    with user_context():
        _set_plugin_setting(name, key, value)


def _set_plugin_setting(name, key, value):
    for p in plugin_loader.PLUGINS:
        s = plugin_settings(p)
        if p.NAME == name and s is not None:
            shown = key.partition(":")[0]  # what follows can be a name of yours, which no log needs
            try:
                if own_guard.is_own(p):
                    own_guard.timed(own_guard.WORK_SECONDS, s.set, key, value)
                else:
                    s.set(key, value)
                log.info("%s.%s changed", name, shown)
            except KeyError:  # gone since the page was drawn
                log.warning("%s.%s: no such setting", name, shown)
            except ValueError:
                log.warning("%s.%s: a value that doesn't fit, not changed", name, shown)
            except BaseException as error:
                if not own_guard.is_own(p):
                    raise
                plugin_loader.own_crashed(p, "SETTINGS", error)
            return


def menu_click(plugin, action, a, b, menu="message", target=""):
    """Run the handler of a plugin's menu entry ("?" lines in core/oncord_native.py)."""
    if not plugin_loader.is_on(plugin):
        return
    log.info("%s menu: %s %s", menu, plugin, action)
    menus.menu_click(menu, plugin, action, a, b, target=target)
