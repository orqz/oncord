# SPDX-License-Identifier: GPL-3.0-or-later
"""Pauses a server's invites with no time limit.
Discord's own setting stops at 24 hours, the INVITES_DISABLED server feature has no end. It needs Manage
Server."""

import oncord_guilds
from oncord_api import Ask, api, ask_menu, server_menu

NAME = "PauseInvitesForever"
DESCRIPTION = "Pauses a server's invites until you turn them back on, after asking you"
CATEGORY = "Servers & Members"
HOW = "Right-click a server, then oncord"
RESTART_NEEDED = False

FEATURE = "INVITES_DISABLED"


def change(gid, pause):
    status, guild = api("GET", f"/guilds/{gid}")
    if status != 200 or not isinstance(guild, dict):
        return f"Couldn't read the server ({status})."
    name = guild.get("name") or gid
    features = [f for f in guild.get("features") or [] if isinstance(f, str)]
    paused = FEATURE in features
    if pause == paused:
        return "Invites to {} are already {}.".format(name, "paused" if paused else "open")
    features = [*features, FEATURE] if pause else [f for f in features if f != FEATURE]
    status, _ = api("PATCH", f"/guilds/{gid}", {"features": features})
    if status == 403:
        return f"You need Manage Server in {name} for that."
    if not 200 <= status < 300:
        return f"Discord said no ({status})."
    return f"Invites to {name} are " + ("paused until you turn them back on." if pause else "open again.")


def ask_pause(gid):
    name = oncord_guilds.guild_name(gid, ask=True) or "this server"
    return Ask(
        f"Pause invites to {name[:60]}? Nobody new can join until you pick Allow Invites Again.",
        f"Yes, Pause Invites to {name}",
        lambda: change(gid, True),
    )


ask_menu("server", NAME, "pause", "Pause Invites", ask_pause)
server_menu(NAME, "resume", "Allow Invites Again", lambda gid: change(gid, False))
