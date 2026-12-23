# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import api, server_menu

NAME = "PauseInvitesForever"
DESCRIPTION = "Pauses a server's invites until you turn them back on"
CATEGORY = "Servers & Members"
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


server_menu(NAME, "pause", "Pause Invites", lambda gid: change(gid, True))
server_menu(NAME, "resume", "Allow Invites Again", lambda gid: change(gid, False))
