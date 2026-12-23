# SPDX-License-Identifier: GPL-3.0-or-later

import role_info
from oncord_api import define_settings, role_menu

NAME = "BetterRoleDot"
DESCRIPTION = "Adds copying a role's colour as hex, RGB or HSL to the role menu"
CATEGORY = "Servers & Members"
HOW = "Right-click a role in a profile, then oncord"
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


EVENTS = role_info.EVENTS
on_dispatch = role_info.on_dispatch
on_response = role_info.on_response


def _coloured(role_id):
    role = role_info.known(role_id)
    return None if role is None else bool(role_info.colours(role))


role_menu(NAME, "copy", "Copy Role Colour", copy_colour, icon="Copy", when=_coloured, shown_unknown=True)
