# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import ServerNames, api, server_menu

NAME = "PauseInvitesForever"
DESCRIPTION = "Pauses a server's invites until you turn them back on"
CATEGORY = "Servers & Members"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

FEATURE = "INVITES_DISABLED"
names = ServerNames()
EVENTS = names.EVENTS


def on_dispatch(event, data):
    return names.on_dispatch(event, data)


def on_command(args):
    words = args.split()
    if not words:
        return None
    action = "pause"
    if words[-1].lower() in ("resume", "status", "pause"):
        action = words.pop().lower()
    found = names.find(" ".join(words))
    if len(found) != 1:
        return names.not_one(found)
    return change(found[0], action)


def change(gid, action):
    status, guild = api("GET", f"/guilds/{gid}")
    if status != 200 or not isinstance(guild, dict):
        return f"Couldn't read the server ({status})."
    name = guild.get("name") or names.get(gid, gid)
    features = [f for f in guild.get("features") or [] if isinstance(f, str)]
    paused = FEATURE in features
    if action == "status":
        return "Invites to {} are {}.".format(name, "paused" if paused else "open")
    if (action == "pause") == paused:
        return "Invites to {} are already {}.".format(name, "paused" if paused else "open")
    features = features + [FEATURE] if action == "pause" else [f for f in features if f != FEATURE]
    status, _ = api("PATCH", f"/guilds/{gid}", {"features": features})
    if status == 403:
        return f"You need Manage Server in {name} for that."
    if not 200 <= status < 300:
        return f"Discord said no ({status})."
    return "Invites to {} are {}.".format(
        name, "paused until you turn them back on" if action == "pause" else "open again"
    )


server_menu(NAME, "pause", "Pause Invites", lambda gid: change(gid, "pause"))
server_menu(NAME, "resume", "Allow Invites Again", lambda gid: change(gid, "resume"))
