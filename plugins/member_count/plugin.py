# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import api, server_menu

NAME = "MemberCount"
DESCRIPTION = "Counts a server's members, in total and online"
CATEGORY = "Servers & Members"
HOW = "Right-click a server, then oncord"
RESTART_NEEDED = False


def num(n):
    return f"{n:,}" if isinstance(n, int) else "?"


def count(gid):
    status, g = api("GET", f"/guilds/{gid}?with_counts=true")
    if status != 200 or not isinstance(g, dict):
        return "Couldn't read the server ({}).".format(status or "no answer")
    return "{}: {} online, {} members".format(
        g.get("name"),
        num(g.get("approximate_presence_count")),
        num(g.get("approximate_member_count")),
    )


server_menu(NAME, "count", "Count Members", count)
