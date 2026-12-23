# SPDX-License-Identifier: GPL-3.0-or-later
"""Helpers for Discord's data: ids, links, flags, message lists, server names."""

import re
import time

import discord_api

CDN = "https://cdn.discordapp.com"
EPOCH_MS = 1420070400000  # ids count milliseconds from 2015-01-01

# message flags
EPHEMERAL = 1 << 6  # "Only you can see this"
SUPPRESS_NOTIFICATIONS = 1 << 12  # sent with @silent
IS_VOICE_MESSAGE = 1 << 13

OBFUSCATED = 1 << 17  # channel flag: you can't open it, so Discord left out the name and the roles

MESSAGE_LISTS = re.compile(r"^/channels/(\d+)/messages(?:/pins|/search)?$|^/guilds/\d+/messages/search$")
# Phoenix keeps pins and search results apart from the channel's history, and a MESSAGE_UPDATE doesn't reach
# them: change their messages before the answer is passed on.
APART_LISTS = re.compile(r"^/channels/\d+/messages/(?:pins|search)$|^/guilds/\d+/messages/search$")


def created_ms(snowflake):
    return (int(snowflake) >> 22) + EPOCH_MS


def new_id(count=0):
    """An id for the current time. count (0 to 4095) keeps ids of one millisecond apart."""
    return str(((int(time.time() * 1000) - EPOCH_MS) << 22) | count)


def id_number(value):
    """An id as an int, to compare ages; 0 for anything that isn't one."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def fetch_message(channel_id, message_id):
    """Ask Discord for one message: (message, None) or (None, what went wrong)."""
    status, data = discord_api.api("GET", f"/channels/{channel_id}/messages?limit=1&around={message_id}")
    if status != 200:
        return None, f"Discord said {status or 'nothing'}."
    for msg in data or []:
        if isinstance(msg, dict) and str(msg.get("id")) == message_id:
            return msg, None
    return None, "Couldn't find that message."


def is_message(d):
    """Messages inside a forward have no id and don't count."""
    return (
        isinstance(d, dict) and "id" in d and "channel_id" in d and "content" in d and isinstance(d.get("author"), dict)
    )


def top_messages(node, is_message=is_message):
    """The messages in an event or API answer, without those nested inside other messages. Takes a list,
    search's list of lists, or pins' {"items": [{"message": ...}]}."""
    if isinstance(node, dict):
        if is_message(node):
            return [node]
        if "messages" in node:
            return top_messages(node.get("messages"), is_message)
        if isinstance(node.get("items"), list):
            return top_messages([i.get("message") for i in node["items"] if isinstance(i, dict)], is_message)
        return []
    if isinstance(node, list):
        return [m for item in node for m in top_messages(item, is_message)]
    return []


class OpenedChannel:
    """Tracks the channel opened last. Call note(req) from on_request."""

    HISTORY = re.compile(r"^/channels/(\d+)/messages$")
    HISTORY_OR_TYPING = re.compile(r"^/channels/(\d+)/(?:messages|typing)$")

    def __init__(self, typing=False):
        """typing: count typing in a channel as opening it."""
        self.id = None
        self._path = self.HISTORY_OR_TYPING if typing else self.HISTORY

    def note(self, req):
        """True if this request means another channel was opened."""
        m = self._path.match(req.oncord_path)
        if not m or m.group(1) == self.id:
            return False
        self.id = m.group(1)
        return True


def default_avatar(user_id, discriminator=None):
    """For a user who has none of their own."""
    if discriminator and discriminator != "0" and str(discriminator).isdigit():
        n = int(discriminator) % 5
    else:
        n = (id_number(user_id) >> 22) % 6
    return f"{CDN}/embed/avatars/{n}.png"


def server_name(guild):
    """The name in a READY guild, GUILD_CREATE or GUILD_UPDATE, or None."""
    return (guild.get("properties") or {}).get("name") or guild.get("name")
