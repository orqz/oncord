# SPDX-License-Identifier: GPL-3.0-or-later
"""Pauses a server's invites with no time limit.
Discord's own setting stops at 24 hours, the INVITES_DISABLED server feature has no end. It needs Manage
Server: the entry is below Discord's Security Actions, whose window has that setting. Without that row it's under oncord
where Discord offers you Server Settings."""

import oncord_guilds
from oncord_api import Ask, api, ask_menu, menu_update, server_menu

NAME = "PauseInvitesForever"
DESCRIPTION = "Pauses a server's invites until you turn them back on, after asking you"
CATEGORY = "Servers & Members"
HOW = "Right-click a server you manage"
RESTART_NEEDED = False

FEATURE = "INVITES_DISABLED"
MANAGE_SERVER = 1 << 5
SECURITY_ACTIONS = "guild-lockdown"  # that row's id
EVENTS = ("READY", "GUILD_CREATE", "GUILD_UPDATE")

paused = {}  # server id -> bool, for those Discord described


def change(gid, pause):
    status, guild = api("GET", f"/guilds/{gid}")
    if status != 200 or not isinstance(guild, dict):
        return f"Couldn't read the server ({status})."
    note(guild)
    name = guild.get("name") or gid
    features = [f for f in guild.get("features") or [] if isinstance(f, str)]
    if pause == (FEATURE in features):
        return "Invites to {} are already {}.".format(name, "paused" if pause else "open")
    features = [*features, FEATURE] if pause else [f for f in features if f != FEATURE]
    status, _ = api("PATCH", f"/guilds/{gid}", {"features": features})
    if status == 403:
        return f"You need Manage Server in {name} for that."
    if not 200 <= status < 300:
        return f"Discord said no ({status})."
    note({"id": gid, "features": features})
    return f"Invites to {name} are " + ("paused until you turn them back on." if pause else "open again.")


def ask_pause(gid):
    if gid not in paused:  # Discord leaves out servers that Phoenix has a copy of: look it up on this click
        status, guild = api("GET", f"/guilds/{gid}")
        if status == 200 and isinstance(guild, dict):
            note(guild)
    name = oncord_guilds.guild_name(gid, ask=True) or "this server"
    if paused.get(gid):
        return Ask(
            f"Invites to {name[:60]} are already paused. Allow them again?",
            f"Yes, Allow Invites to {name}",
            lambda: change(gid, False),
        )
    return Ask(
        f"Pause invites to {name[:60]}? Nobody new can join until you pick Allow Invites Again.",
        f"Yes, Pause Invites to {name}",
        lambda: change(gid, True),
    )


def note(g):
    gid = str(g.get("id") or "")
    props = g.get("properties") if isinstance(g.get("properties"), dict) else g
    if gid and isinstance(props.get("features"), list):
        paused[gid] = FEATURE in props["features"]
        menu_update("server", gid)


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event == "READY":
        for g in data.get("guilds") or []:
            if isinstance(g, dict):
                note(g)
    elif event in ("GUILD_CREATE", "GUILD_UPDATE"):
        note(data)
    return False


def manages(gid):
    return oncord_guilds.may(gid, MANAGE_SERVER) is not False


def can_pause(gid):
    return manages(gid) and not paused.get(gid)


def can_resume(gid):
    return manages(gid) and paused.get(gid, False)


ask_menu(
    "server",
    NAME,
    "pause",
    "Pause Invites Without End",
    ask_pause,
    when=can_pause,
    shown_unknown=True,
    manage=True,
    below=SECURITY_ACTIONS,
)
server_menu(
    NAME,
    "resume",
    "Allow Invites Again",
    lambda gid: change(gid, False),
    when=can_resume,
    manage=True,
    below=SECURITY_ACTIONS,
)
