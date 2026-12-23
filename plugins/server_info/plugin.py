# SPDX-License-Identifier: GPL-3.0-or-later
"""Adds "Server Info" to a server's menu, as much as fits in a notice."""

from datetime import datetime

from oncord_api import api, created_ms, known_user, server_menu, who

NAME = "ServerInfo"
DESCRIPTION = "Shows the owner, age, members and boosts of a server"
CATEGORY = "Servers & Members"
HOW = "Right-click the server, then oncord"
RESTART_NEEDED = False


def menu_info(gid):
    status, g = api("GET", f"/guilds/{gid}?with_counts=true")
    if status != 200 or not isinstance(g, dict):
        return "Couldn't read the server ({}).".format(status or "no answer")
    owner = known_user(g["owner_id"]) if g.get("owner_id") else None
    made = datetime.fromtimestamp(created_ms(gid) / 1000)
    return " · ".join(
        [g.get("name") or gid]
        + (["owned by " + who(owner)] if owner else [])
        + [
            "made {} {}".format(made.day, made.strftime("%b %Y")),
            "{:,} members, {:,} online".format(
                g.get("approximate_member_count") or 0, g.get("approximate_presence_count") or 0
            ),
            "{} boosts (level {})".format(g.get("premium_subscription_count") or 0, g.get("premium_tier") or 0),
            "{} roles".format(len(g.get("roles") or [])),
        ]
    )


server_menu(NAME, "info", "Server Info", menu_info)
