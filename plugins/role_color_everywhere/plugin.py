# SPDX-License-Identifier: GPL-3.0-or-later
"""Draws names in their role's colour in more places.
The colours are in Phoenix; native.c looks them up when it draws a name. native-role-colors.txt has
"user id<TAB>server id" for people in voice, since their names don't say which server they're in, and
native-role-colors-typing.txt has "name<TAB>server id user id" for people typing, the name as its fnv1a."""

import time

import chat_rows
import oncord_guilds
from oncord_api import define_settings

NAME = "RoleColorEverywhere"
DESCRIPTION = "Gives names their role's colour in voice, typing, lists and mentions"
CATEGORY = "Appearance"
NATIVE = True
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "mentions": {
            "type": "bool",
            "label": "Mentions",
            "description": "Colours the mention of a person",
            "default": True,
        },
        "voice": {
            "type": "bool",
            "label": "Voice channels",
            "description": "Colours the people below a voice channel",
            "default": True,
        },
        "typing": {
            "type": "bool",
            "label": "Typing",
            "description": "Colours who is typing",
            "default": True,
        },
        "list": {
            "type": "bool",
            "label": "Member list",
            "description": "Colours the headings of roles",
            "default": True,
        },
        "reactions": {
            "type": "bool",
            "label": "Reactions",
            "description": "Colours the list of who reacted",
            "default": True,
        },
        "polls": {
            "type": "bool",
            "label": "Polls",
            "description": "Colours the list of who voted",
            "default": True,
        },
    },
)

FILE = chat_rows.ChatFile("role-colors")
VOICE = ("READY", "READY_SUPPLEMENTAL", "GUILD_CREATE", "PASSIVE_UPDATE_V1", "PASSIVE_UPDATE_V2", "VOICE_STATE_UPDATE")
TYPING = chat_rows.ChatFile("role-colors-typing")
TYPING_FOR = 15  # seconds
typing = {}  # name -> (user id, when)


def write_servers():
    """Someone who leaves voice keeps their line: it's only read while they are drawn there."""
    if any([FILE.set(uid, gid) for uid, gid in oncord_guilds.voice_servers().items() if FILE.lines.get(uid) != gid]):
        FILE.write()


def name_key(name):
    h = 0xCBF29CE484222325
    for byte in name.encode("utf-8", "surrogatepass"):
        h = (h ^ byte) * 0x100000001B3 & 0xFFFFFFFFFFFFFFFF
    return h


def someone_types(data):
    """The line only has names: two people with one name at the same time get no colour."""
    member = data.get("member")
    if not (data.get("guild_id") and isinstance(member, dict) and isinstance(member.get("user"), dict)):
        return
    user, now = member["user"], time.time()
    name = member.get("nick") or user.get("global_name") or user.get("username")
    if not name:
        return
    uid, before = str(data.get("user_id")), typing.get(name)
    unclear = before and before[0] != uid and now - before[1] < TYPING_FOR
    typing[name] = ("" if unclear else uid, now)
    for old in [n for n, (_uid, at) in typing.items() if now - at > TYPING_FOR]:
        del typing[old]
    if TYPING.set(name_key(name), "0" if unclear else f"{data['guild_id']} {uid}"):
        while len(TYPING.lines) > 200:
            TYPING.lines.popitem(last=False)
        TYPING.write()


def on_dispatch(event, data):
    if event == "TYPING_START" and isinstance(data, dict):
        someone_types(data)
    if event in VOICE:
        write_servers()
    return False


def on_switch(on):
    if on:
        write_servers()
