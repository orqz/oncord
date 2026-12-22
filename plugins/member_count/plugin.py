# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import ServerNames, api, server_menu

NAME = "MemberCount"
DESCRIPTION = "Counts a server's members, in total and online"
CATEGORY = "Servers & Members"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

names = ServerNames()
EVENTS = names.EVENTS


def on_dispatch(event, data):
    return names.on_dispatch(event, data)


def num(n):
    return f"{n:,}" if isinstance(n, int) else "?"


def on_command(args):
    if not args.strip():
        return "Use: membercount <server name or id>"
    found = names.find(args)
    if len(found) != 1:
        return names.not_one(found)
    return count(found[0])


def count(gid):
    status, g = api("GET", f"/guilds/{gid}?with_counts=true")
    if status != 200 or not isinstance(g, dict):
        return "Couldn't read the server ({}).".format(status or "no answer")
    return "{}: {} online, {} members".format(
        g.get("name") or names.get(gid, gid),
        num(g.get("approximate_presence_count")),
        num(g.get("approximate_member_count")),
    )


server_menu(NAME, "count", "Count Members", count)
