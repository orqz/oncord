# SPDX-License-Identifier: GPL-3.0-or-later
"""Adds a role's colour and icon to its right-click menu. There is no "Edit
Role": Phoenix has "Open in Server Settings" for that."""

import role_info
from oncord_api import define_settings, open_link, role_menu

NAME = "BetterRoleContext"
DESCRIPTION = "Adds copying a role's colour and opening its icon to the role menu"
CATEGORY = "Servers & Members"
HOW = "Right-click a role in a profile"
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


EVENTS = role_info.EVENTS
on_dispatch = role_info.on_dispatch
on_response = role_info.on_response


# They also show for a role oncord doesn't know yet. BetterRoleDot's colour entry has a choice of format, so
# its one wins.
role_menu(
    NAME,
    "colour",
    "Copy Role Colour",
    role_info.copy_colour,
    icon="Copy",
    when=_has(lambda r: bool(role_info.colours(r))),
    shown_unknown=True,
    unless="BetterRoleDot",
    top=True,
)
role_menu(
    NAME,
    "icon",
    "Open Role Icon",
    view_icon,
    icon="Image",
    when=_has(lambda r: bool(r.get("icon") or r.get("unicode_emoji"))),
    shown_unknown=True,
    top=True,
)
