# SPDX-License-Identifier: GPL-3.0-or-later

import menus
import plugin_loader
from discord_api import user_context
from logs import log
from plugin_settings import PluginSettings


def plugin_settings(plugin):
    s = getattr(plugin, "SETTINGS", None)
    return s if isinstance(s, PluginSettings) else None


def plugin_command(name, args):
    with user_context():
        return plugin_loader.call(plugin_loader.find(name), "on_command", args)


def plugin_setting_rows():
    rows = []
    for p in plugin_loader.PLUGINS:
        s = plugin_settings(p)
        if s is None:
            continue
        for key, d, value in s.items():
            rows.append(
                (p.NAME, key, d["type"], value, d.get("label", key), d.get("description", ""), d.get("options", []))
            )
    return rows


def set_plugin_setting(name, key, value):
    with user_context():
        _set_plugin_setting(name, key, value)


def _set_plugin_setting(name, key, value):
    for p in plugin_loader.PLUGINS:
        s = plugin_settings(p)
        if p.NAME == name and s is not None and key in s.defs:
            try:
                s.set(key, value)
                log.info("%s.%s set to %r", name, key, value)
            except ValueError as e:
                log.warning("%s.%s: bad value %r (%s)", name, key, value, e)
            return


def menu_click(plugin, action, a, b, menu="message"):
    if not plugin_loader.is_on(plugin):
        return
    log.info("%s menu: %s %s", menu, plugin, action)
    menus.menu_click(menu, plugin, action, a, b)
