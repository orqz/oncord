# SPDX-License-Identifier: GPL-3.0-or-later
"""Adds "Find Voice Channel" to a person's menu.
Phoenix's READY is partial, so for some servers nobody is seen in voice until someone joins or leaves.
That's why the answer says "that oncord has seen"."""

import oncord_guilds
from oncord_api import known_user, user_menu, users_in

NAME = "UserVoiceShow"
DESCRIPTION = "Tells you which voice channel someone is in"
CATEGORY = "Voice"
HOW = "Right-click a person, then oncord"

users = {}  # user id -> {"username", "global_name"}


def remember_users(data):
    for u in users_in(data):
        users[str(u["id"])] = {"username": u.get("username") or "", "global_name": u.get("global_name")}


def on_dispatch(event, data):
    if event in ("READY", "READY_SUPPLEMENTAL", "GUILD_CREATE", "VOICE_STATE_UPDATE") and isinstance(data, dict):
        remember_users(data)
    return False


def menu_voice(uid, gid):
    """Where they are in voice, in one line."""
    person = users.get(uid) or known_user(uid) or {}
    name = person.get("global_name") or person.get("username") or "That person"
    place = oncord_guilds.voice_of(uid)
    if place is None:
        return f"{name} isn't in a voice channel that oncord has seen."
    server, cid = place
    if server is None:
        return f"{name} is in a call in a DM or group."
    return "{} is in {} on {}.".format(
        name,
        oncord_guilds.channel_name(cid, ask=True) or "a voice channel",
        oncord_guilds.guild_name(server, ask=True) or "a server",
    )


user_menu(NAME, "find", "Find Voice Channel", menu_voice)
