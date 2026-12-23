# SPDX-License-Identifier: GPL-3.0-or-later
"""Settings that aren't kept in the config: buttons, texts, and a list that changes (define_settings(more=...))."""

import types
from unittest import mock

from parity_common import P  # noqa: F401

import oncord_api
import plugin_commands
import plugin_loader

clicks, shelf = [], {"tea": "hot"}


def jars():
    return {
        f"jar:{name}": {
            "type": "string",
            "label": name,
            "description": "",
            "options": [("", "Delete")],
            "get": lambda name=name: shelf[name],
            "set": lambda text, name=name: shelf.update({name: text}) if text else shelf.pop(name),
        }
        for name in shelf
    }


SETTINGS = oncord_api.define_settings(
    "Kinds",
    {
        "size": {
            "type": "select",
            "description": "",
            "default": "s",
            "options": lambda: [("s", "Small"), ("b", "Big")],
        },
        "ring": {"type": "button", "description": "", "options": [("once", "Ring")], "on_click": clicks.append},
        "note": {"type": "info", "description": "Only a text"},
    },
    more=jars,
)
plugin = types.SimpleNamespace(NAME="Kinds", SETTINGS=SETTINGS)


def rows():
    return {row[1]: row for row in plugin_commands.plugin_setting_rows()}


def click(key, value):
    plugin_commands.set_plugin_setting("Kinds", key, value)


with mock.patch.object(plugin_loader, "PLUGINS", [plugin]):
    shown = rows()
    assert list(shown) == ["size", "ring", "note", "jar:tea"]
    assert shown["size"][2:4] == ("select", "s") and shown["size"][6] == [("s", "Small"), ("b", "Big")]
    assert shown["ring"][2:4] == ("select", "") and shown["ring"][6] == [("once", "Ring")], "a choice that never stays"
    assert shown["note"][2:4] == ("info", "")
    assert shown["jar:tea"][2:4] == ("string", "hot") and shown["jar:tea"][6] == [("", "Delete")]

    click("size", "b")
    click("ring", "once")
    click("ring", "twice")
    click("note", "x")
    click("jar:tea", "cold")
    assert SETTINGS.store.size == "b" and clicks == ["once"] and shelf == {"tea": "cold"}
    assert oncord_api.config("Kinds") == {"size": "b"}, "the others keep nothing"
    click("jar:tea", "")
    assert not shelf and "jar:tea" not in rows()
    click("jar:tea", "again")  # the page still showed it
    assert not shelf
print("setting kinds ok")
