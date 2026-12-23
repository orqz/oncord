# SPDX-License-Identifier: GPL-3.0-or-later
"""Copies a role's colour with a click on its dot in a profile (native.c), or from the role's right-click
menu, there all of them for a gradient."""

import re

import role_info
from oncord_api import copy_text, define_settings, notify, role_menu

NAME = "BetterRoleDot"
DESCRIPTION = "Copies a role's colour as hex, RGB or HSL when you click its dot"
CATEGORY = "Servers & Members"
HOW = None
NATIVE = True
PARTLY_NATIVE = True
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "format": {
            "type": "select",
            "label": "Colour format",
            "description": "How the copied colour is written",
            "options": [("hex", "#rrggbb"), ("rgb", "rgb(r, g, b)"), ("hsl", "hsl(h, s%, l%)")],
            "default": "hex",
        },
    },
)


def copy_colour(guild_id, role_id):
    return role_info.copy_colour(guild_id, role_id, SETTINGS.store.format)


def on_command(args):
    """A click on a role's dot: its colour, rrggbb."""
    if re.fullmatch("[0-9a-f]{6}", args):
        text = role_info.spell(int(args, 16), SETTINGS.store.format)
        notify(f"Copied {text}" if copy_text(text) else f"Couldn't reach the clipboard; here it is: {text}")


EVENTS = role_info.EVENTS
on_dispatch = role_info.on_dispatch
on_response = role_info.on_response
on_switch = role_info.on_switch


def _coloured(role_id):
    role = role_info.known(role_id)
    return None if role is None else bool(role_info.colours(role))


role_menu(NAME, "copy", "Copy Role Colour", copy_colour, icon="Copy", when=_coloured, shown_unknown=True, top=True)
