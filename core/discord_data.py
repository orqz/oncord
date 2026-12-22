# SPDX-License-Identifier: GPL-3.0-or-later

import re
import time

import discord_api

CDN = "https://cdn.discordapp.com"
EPOCH_MS = 1420070400000  # ids count milliseconds from 2015-01-01

# message flags
EPHEMERAL = 1 << 6  # "Only you can see this"
SUPPRESS_NOTIFICATIONS = 1 << 12  # sent with @silent
IS_VOICE_MESSAGE = 1 << 13

MESSAGE_LINK = re.compile(
    r"\bhttps?://(?:www\.|ptb\.|canary\.)?discord(?:app)?\.com/channels/(?:@me|[0-9]+)/([0-9]+)/([0-9]+)"
)
MESSAGE_LISTS = re.compile(r"^/channels/(\d+)/messages(?:/pins|/search)?$|^/guilds/\d+/messages/search$")
APART_LISTS = re.compile(r"^/channels/\d+/messages/(?:pins|search)$|^/guilds/\d+/messages/search$")

_MENTION_OR_ID = re.compile(r"^(?:<@!?(\d+)>|(\d+))$")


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


def user_id_in(text):
    m = _MENTION_OR_ID.match(text)
    return (m.group(1) or m.group(2)) if m else None


def fetch_message(channel_id, message_id):
    """Ask Discord for one message: (message, None) or (None, what went wrong)."""
    status, data = discord_api.api("GET", f"/channels/{channel_id}/messages?limit=1&around={message_id}")
    if status != 200:
        return None, f"Discord said {status or 'nothing'}."
    for msg in data or []:
        if isinstance(msg, dict) and str(msg.get("id")) == message_id:
            return msg, None
    return None, "Couldn't find that message."


def top_messages(node, is_message):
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
        m = self._path.match(getattr(req, "oncord_path", ""))
        if not m or m.group(1) == self.id:
            return False
        self.id = m.group(1)
        return True


def default_avatar(user_id, discriminator=None):
    if discriminator and discriminator != "0" and str(discriminator).isdigit():
        n = int(discriminator) % 5
    else:
        n = (id_number(user_id) >> 22) % 6
    return f"{CDN}/embed/avatars/{n}.png"


def server_name(guild):
    """The name in a READY guild, GUILD_CREATE or GUILD_UPDATE, or None."""
    return (guild.get("properties") or {}).get("name") or guild.get("name")


def ids_by_name(names, text):
    low = text.lower()
    exact = [i for i, name in names.items() if (name or "").lower() == low]
    return exact or [i for i, name in names.items() if low and low in (name or "").lower()]


class ServerNames(dict):

    EVENTS = ("READY", "GUILD_CREATE", "GUILD_UPDATE", "GUILD_DELETE")

    def on_dispatch(self, event, data):
        if not isinstance(data, dict):
            return False
        if event == "READY":
            for g in data.get("guilds") or []:
                if isinstance(g, dict) and g.get("id"):
                    self[g["id"]] = server_name(g) or g["id"]
        elif event in ("GUILD_CREATE", "GUILD_UPDATE") and data.get("id"):
            self[data["id"]] = server_name(data) or self.get(data["id"]) or data["id"]
        elif event == "GUILD_DELETE":
            self.pop(data.get("id"), None)
        return False

    def find(self, text):
        text = text.strip()
        if text.isdigit():
            return [text]
        self.update(discord_api.guild_names())
        return ids_by_name(self, text)

    def not_one(self, found):
        return "Which one? " + ", ".join(self[g] for g in found[:10]) if found else "No server called that."
