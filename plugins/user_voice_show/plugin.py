# SPDX-License-Identifier: GPL-3.0-or-later

import re

import oncord_guilds
from oncord_api import known_user, user_menu, users_in

NAME = "UserVoiceShow"
DESCRIPTION = "Tells you which voice channel someone is in"
CATEGORY = "Voice"
ENABLED_BY_DEFAULT = False

users = {}  # user id -> {"username", "global_name"}
MENTION = re.compile(r"^<@!?(\d+)>$")


def remember_users(data):
    for u in users_in(data):
        users[str(u["id"])] = {"username": u.get("username") or "", "global_name": u.get("global_name")}


def on_dispatch(event, data):
    if event in ("READY", "READY_SUPPLEMENTAL", "GUILD_CREATE", "VOICE_STATE_UPDATE") and isinstance(data, dict):
        remember_users(data)
    return False


def find_user(text):
    text = text.strip()
    m = MENTION.match(text)
    if m or text.isdigit():
        return [m.group(1) if m else text]
    low = text.lower().lstrip("@")
    names = {uid: [n.lower() for n in (u["username"], u["global_name"]) if n] for uid, u in users.items()}
    exact = [uid for uid, ns in names.items() if low in ns]
    return exact or [uid for uid, ns in names.items() if low and any(low in n for n in ns)]


def who(uid):
    u = users.get(uid) or {}
    return u.get("global_name") or u.get("username") or f"<@{uid}>"


def on_command(args):
    if not args.strip():
        return "Use: voice <user id, @mention or name>"
    found = find_user(args)
    if len(found) != 1:
        if not found:
            return "I haven't seen anyone called that."
        return "Which one? " + ", ".join(f"{who(u)} ({u})" for u in found[:10])
    uid = found[0]
    place = oncord_guilds.voice_of(uid)
    if place is None:
        return (
            f"**{who(uid)}** isn't in any voice channel oncord has seen. (oncord only knows voice channels of "
            "servers Discord has sent it voice states for since it started.)"
        )
    gid, cid = place
    if gid is None:
        return f"**{who(uid)}** is in a call in <#{cid}>.\nhttps://discord.com/channels/@me/{cid}"
    name = oncord_guilds.channel_name(cid, ask=True)
    channel = f"**{name}**" if name else f"<#{cid}>"
    return f"**{who(uid)}** is in {channel} on **{oncord_guilds.guild_name(gid, ask=True) or gid}**.\nhttps://discord.com/channels/{gid}/{cid}"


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
