# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared by the role-menu plugins (BetterRoleContext, BetterRoleDot): the clicked role, its colours and
its icon. Profiles don't say which server their roles are in; on_response() learns that from the answers
Phoenix gets."""

import colorsys
import re

import oncord_guilds
from oncord_api import CDN, copy_text, menu_update, role_guild

PROFILE = re.compile(r"^/users/\d+/profile$")


def find(guild_id, role_id):
    """(guild id, role dict); either is None if not found. May ask Discord, so call it from the click's
    thread."""
    gid = guild_id or role_guild(role_id)
    if not gid:
        return None, None
    role = oncord_guilds.roles(gid).get(str(role_id)) or oncord_guilds.roles(gid, ask=True).get(str(role_id))
    return gid, role


def known(role_id):
    """The role dict if oncord has seen it, else None. Never asks Discord."""
    gid = role_guild(role_id)
    return oncord_guilds.roles(gid).get(str(role_id)) if gid else None


def icons_show(role_id):
    """False if the role's server is known to have no role icons (Discord gives them from boost level 2)."""
    g = oncord_guilds.guild(role_guild(role_id)) or {}
    return g.get("features") is None or "ROLE_ICONS" in g["features"] or (g.get("premium_tier") or 0) >= 2


def colours(role):
    """As 0xRRGGBB, main one first; [] for none, two or three for a gradient."""
    got = []
    c = role.get("colors") if isinstance(role.get("colors"), dict) else {}
    for key in ("primary_color", "secondary_color", "tertiary_color"):
        if isinstance(c.get(key), int) and c[key] and c[key] not in got:
            got.append(c[key])
    if not got and isinstance(role.get("color"), int) and role["color"]:
        got.append(role["color"])
    return got


def spell(value, fmt="hex"):
    """0xRRGGBB as "#rrggbb", "rgb(r, g, b)" or "hsl(h, s%, l%)"."""
    r, g, b = (value >> 16) & 255, (value >> 8) & 255, value & 255
    if fmt == "rgb":
        return f"rgb({r}, {g}, {b})"
    if fmt == "hsl":
        h, line, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        return f"hsl({round(h * 360)}, {round(s * 100)}%, {round(line * 100)}%)"
    return f"#{value:06x}"


def icon_url(role, fmt="png", size=512):
    """The link of an uploaded role icon, or None if it has none (or an emoji)."""
    icon = role.get("icon")
    if not icon:
        return None
    fmt = fmt if fmt in ("png", "webp", "jpg") else "png"
    return f"{CDN}/role-icons/{role['id']}/{icon}.{fmt}?size={size}"


def copy_colour(guild_id, role_id, fmt="hex"):
    """Returns what to tell the user."""
    _gid, role = find(guild_id, role_id)
    if not role:
        return "Couldn't find that role."
    found = colours(role)
    if not found:
        return f"{role.get('name') or 'That role'} has no colour."
    text = " ".join(spell(c, fmt) for c in found)
    return f"Copied {text}" if copy_text(text) else f"Couldn't reach the clipboard; here it is: {text}"


# hooks for the plugins that use this module
EVENTS = ("READY", "GUILD_CREATE", "GUILD_UPDATE", "GUILD_ROLE_CREATE", "GUILD_ROLE_UPDATE")


def on_dispatch(event, data):
    if event not in EVENTS or not isinstance(data, dict):
        return
    if event == "READY":
        servers = data.get("guilds") or []
    elif event == "GUILD_UPDATE":  # it may have won or lost role icons
        servers = [{"roles": list(oncord_guilds.roles(data.get("id")).values())}]
    else:
        servers = [data if event == "GUILD_CREATE" else {"roles": [data.get("role")]}]
    roles = [r for g in servers if isinstance(g, dict) for r in g.get("roles") or []]
    menu_update("role", *(r["id"] for r in roles if isinstance(r, dict) and r.get("id")))


def on_switch(on):
    """The roles seen while the plugin was off. The ones with an icon come last, as the menus keep the newest answers."""
    if on:
        roles = [r for g in oncord_guilds.guild_ids() for r in oncord_guilds.roles(g).values()]
        menu_update("role", *(r["id"] for r in sorted(roles, key=lambda r: bool(r["icon"] or r["unicode_emoji"]))))


def on_response(req, data):
    """Learn from a profile answer for a server that the member's roles belong to it."""
    if not isinstance(data, dict) or not PROFILE.match(req.oncord_path):
        return
    gm = data.get("guild_member") if isinstance(data.get("guild_member"), dict) else {}
    gid = (
        (data.get("guild_member_profile") or {}).get("guild_id")
        if isinstance(data.get("guild_member_profile"), dict)
        else None
    )
    if gid and isinstance(gm.get("roles"), list):
        oncord_guilds.note_roles(str(gid), gm["roles"])
