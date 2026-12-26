# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows what's typed in the chat bar as a message that only you see. Files waiting there aren't in it: their list
hasn't been found in Phoenix yet."""

import re
from urllib.parse import unquote

import account
import oncord_guilds
from oncord_api import known_user, local_message, send_event

NAME = "PreviewMessage"
DESCRIPTION = "Shows you your message as it will look, before you send it"
CATEGORY = "Chat"
HOW = "Type something, then click the eye in the chat bar"
NATIVE = True
RESTART_NEEDED = False

ASKED = re.compile(r"show (\d+) (\S+)")
MENTION = re.compile(r"<@!?(\d+)>")
ROLE = re.compile(r"<@&(\d+)>")


def on_command(args):
    m = ASKED.fullmatch(args or "")
    if not m or not account.my_id():
        return
    text = unquote(m[2]).strip()
    if text:
        send_event("MESSAGE_CREATE", preview(m[1], text))


def preview(channel_id, text):
    msg = local_message(channel_id, text)
    msg["author"] = dict(account.me)
    people = (known_user(uid) for uid in dict.fromkeys(MENTION.findall(text)))
    msg["mentions"] = [u for u in people if u]
    msg["mention_roles"] = list(dict.fromkeys(ROLE.findall(text)))
    guild = (oncord_guilds.channel(channel_id) or {}).get("guild_id")
    if guild:
        msg["guild_id"] = guild
    return msg
