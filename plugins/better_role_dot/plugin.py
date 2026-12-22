# SPDX-License-Identifier: GPL-3.0-or-later

import role_info
from oncord_api import copy_text, define_settings, menu_update, role_menu

NAME = "BetterRoleDot"
DESCRIPTION = "Adds copying a role's colour as hex, RGB or HSL to the role menu"
CATEGORY = "Servers & Members"
ENABLED_BY_DEFAULT = False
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
    _gid, role = role_info.find(guild_id, role_id)
    if not role:
        return "Couldn't find that role."
    found = role_info.colours(role)
    if not found:
        return f"{role.get('name') or 'That role'} has no colour."
    text = " ".join(role_info.spell(c, SETTINGS.store.format) for c in found)
    return f"Copied {text}" if copy_text(text) else f"Couldn't reach the clipboard; here it is: {text}"


def on_dispatch(event, data):
    if event in ("GUILD_ROLE_CREATE", "GUILD_ROLE_UPDATE") and isinstance(data, dict):
        rid = (data.get("role") or {}).get("id") if isinstance(data.get("role"), dict) else None
        if rid:
            menu_update("role", rid)
    return False


def on_response(req, data):
    role_info.note_profile(req, data)
    return False


def _coloured(role_id):
    role = role_info.known(role_id)
    return None if role is None else bool(role_info.colours(role))


role_menu(NAME, "copy", "Copy Role Colour", copy_colour, icon="Copy", when=_coloured, shown_unknown=True)
