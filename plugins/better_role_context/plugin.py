# SPDX-License-Identifier: GPL-3.0-or-later

import role_info
from oncord_api import copy_text, define_settings, menu_update, open_link, role_menu

NAME = "BetterRoleContext"
DESCRIPTION = "Adds copying a role's colour and opening its icon to the role menu"
CATEGORY = "Servers & Members"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "roleIconFileFormat": {
            "type": "select",
            "label": "Role icon format",
            "description": "The file type Open Role Icon opens",
            "options": [("png", "PNG"), ("webp", "WebP"), ("jpg", "JPEG")],
            "default": "png",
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
    text = " ".join(role_info.spell(c) for c in found)
    return f"Copied {text}" if copy_text(text) else f"Couldn't reach the clipboard; here it is: {text}"


def view_icon(guild_id, role_id):
    _gid, role = role_info.find(guild_id, role_id)
    if not role:
        return "Couldn't find that role."
    url = role_info.icon_url(role, SETTINGS.store.roleIconFileFormat)
    if url:
        return None if open_link(url) else url
    if role.get("unicode_emoji"):
        return f"{role.get('name') or 'This role'}'s icon is {role['unicode_emoji']}"
    return f"{role.get('name') or 'That role'} has no icon."


def _has(test):
    def when(role_id):
        role = role_info.known(role_id)
        return None if role is None else test(role)

    return when


def on_dispatch(event, data):
    if event in ("GUILD_ROLE_CREATE", "GUILD_ROLE_UPDATE") and isinstance(data, dict):
        rid = (data.get("role") or {}).get("id") if isinstance(data.get("role"), dict) else None
        if rid:
            menu_update("role", rid)
    return False


def on_response(req, data):
    role_info.note_profile(req, data)
    return False


role_menu(
    NAME,
    "colour",
    "Copy Role Colour",
    copy_colour,
    icon="Copy",
    when=_has(lambda r: bool(role_info.colours(r))),
    shown_unknown=True,
    unless="BetterRoleDot",
)
role_menu(
    NAME,
    "icon",
    "Open Role Icon",
    view_icon,
    icon="Image",
    when=_has(lambda r: bool(r.get("icon") or r.get("unicode_emoji"))),
    shown_unknown=True,
)
