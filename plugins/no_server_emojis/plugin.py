# SPDX-License-Identifier: GPL-3.0-or-later
"""Leaves custom emojis out of the ':' suggestions. A suggestion only says the name of its emoji's server, so
native-server-emojis.txt has that of the server you're in."""

import threading

import chat_rows
import oncord_guilds
from oncord_api import OpenedChannel, define_settings

NAME = "NoServerEmojis"
DESCRIPTION = "Leaves custom emojis out of the suggestions while you type"
CATEGORY = "Chat"
NATIVE = True
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "shownEmojis": {
            "type": "select",
            "label": "Suggest",
            "description": "Which emojis you see after typing a colon",
            "default": "onlyUnicode",
            "options": [
                ("onlyUnicode", "Only standard emojis"),
                ("currentServer", "Also those of the server you're in"),
                ("all", "All, like Discord"),
            ],
            "on_change": lambda _value: look_up(),
        },
    },
)

FILE = chat_rows.ChatFile("server-emojis")
opened = OpenedChannel(typing=True)  # a channel opened before isn't asked for again, but you type to see suggestions


def note_server(channel_id, ask=False):
    """False if its server's name isn't known yet."""
    gid = (oncord_guilds.channel(channel_id) or {}).get("guild_id")
    name = oncord_guilds.guild_name(gid, ask=ask) if gid else ""
    if channel_id == opened.id and FILE.option("server", (name or "").replace("\t", " ")):
        FILE.write()
    return name is not None


def look_up():
    if opened.id and SETTINGS.store.shownEmojis == "currentServer" and not note_server(opened.id):
        threading.Thread(target=note_server, args=(opened.id, True), daemon=True).start()


def on_request(req):
    if opened.note(req):
        look_up()
