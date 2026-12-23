# SPDX-License-Identifier: GPL-3.0-or-later
"""Adds "Server Info" to a server's menu: a dialog, or a short notice where oncord can't draw one."""

from datetime import datetime

import dialogs
import oncord_guilds
from oncord_api import CDN, api, copy_text, created_ms, find_user, notify, server_menu, who

NAME = "ServerInfo"
DESCRIPTION = "Shows the owner, age, members and boosts of a server"
CATEGORY = "Servers & Members"
HOW = "Right-click the server, then oncord"
NATIVE = True
PARTLY_NATIVE = True
RESTART_NEEDED = False

VERIFICATION = ["None", "Low", "Medium", "High", "Highest"]


def day(when):
    return f"{when.day} {when:%b %Y}"


def joined(gid):
    try:
        return day(datetime.fromisoformat((oncord_guilds.guild(gid) or {}).get("joined_at")).astimezone())
    except (TypeError, ValueError):
        return ""


def owner_of(gid, g):
    """The owner's name, from their profile if oncord hasn't seen them."""
    uid = g.get("owner_id")
    if not uid:
        return ""
    person, _status, _answer = find_user(uid, gid)
    return who(person) if person else ""


def facts(gid, g):
    """[(label, value)], without those nobody knows."""
    known = oncord_guilds.guild(gid) or {}
    channels = [c for c in oncord_guilds.channels_in(gid) if c["type"] != 4] if known.get("channels_known") else []
    level = g.get("verification_level")
    vanity = g.get("vanity_url_code")
    boosts, tier = g.get("premium_subscription_count") or 0, g.get("premium_tier") or 0
    rows = [
        ("Owner", owner_of(gid, g)),
        ("Members", f"{g.get('approximate_member_count') or 0:,}"),
        ("Online", f"{g.get('approximate_presence_count') or 0:,}"),
        ("Boosts", f"{boosts:,} (level {tier})"),
        ("Created", day(datetime.fromtimestamp(created_ms(gid) / 1000))),
        ("Joined", joined(gid)),
        ("Channels", f"{len(channels):,}" if channels else ""),
        ("Roles", f"{max(len(g.get('roles') or []) - 1, 0):,}"),  # without @everyone
        ("Verification", VERIFICATION[level] if level in range(len(VERIFICATION)) else ""),
        ("Language", g.get("preferred_locale")),
        ("Invite Link", f"discord.gg/{vanity}" if vanity else ""),
    ]
    return [(label, value) for label, value in rows if value]


def menu_info(gid):
    status, g = api("GET", f"/guilds/{gid}?with_counts=true")
    if status != 200 or not isinstance(g, dict):
        return "Couldn't read the server ({}).".format(status or "no answer")
    name = g.get("name") or gid
    rows = facts(gid, g)
    icon = f"{CDN}/icons/{gid}/{g['icon']}.webp?size=100&quality=lossless" if g.get("icon") else ""
    vanity = g.get("vanity_url_code")
    buttons = [("Copy Invite Link", f"copy https://discord.gg/{vanity}")] if vanity else []
    if dialogs.show(NAME, name, g.get("description") or "", icon=icon, fields=rows, buttons=buttons):
        return None
    return " · ".join([name] + [f"{label}: {value}" for label, value in rows[:8]])


def on_command(args):
    """A click on a button of the dialog."""
    what, _, value = args.partition(" ")
    if what == "copy":
        notify(f"Copied: {value}" if copy_text(value) else value)


server_menu(NAME, "info", "Server Info", menu_info)
