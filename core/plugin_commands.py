# SPDX-License-Identifier: GPL-3.0-or-later
"""Passes the user's actions (settings, native panel buttons, menu clicks) on to plugins, in
discord_api.user_context, so their requests may change things."""

import menus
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
        s = plugin_settings(p)
        if s is None:
            continue
        for key, d, value in s.items():
            kind = "select" if d["type"] == "button" else d["type"]  # to the page: choices, none of them chosen
            rows.append((p.NAME, key, kind, value, d.get("label", key), d.get("description", ""), s.options(d)))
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
                s.set(key, value)
                log.info("%s.%s changed", name, shown)
            except KeyError:  # gone since the page was drawn
                log.warning("%s.%s: no such setting", name, shown)
            except ValueError:
                log.warning("%s.%s: a value that doesn't fit, not changed", name, shown)
            return


def menu_click(plugin, action, a, b, menu="message", target=""):
    """Run the handler of a plugin's menu entry ("?" lines in core/oncord_native.py)."""
    if not plugin_loader.is_on(plugin):
        return
    log.info("%s menu: %s %s", menu, plugin, action)
    menus.menu_click(menu, plugin, action, a, b, target=target)
