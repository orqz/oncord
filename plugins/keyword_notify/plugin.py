# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows a notice when someone else's message has one of your keywords, or is from someone you listed."""

import re

import blocked_people
import oncord_guilds
from oncord_api import ONCORD_USER_ID, config, define_settings, my_id, notify, save_config, who

NAME = "KeywordNotify"
DESCRIPTION = "Tells you about your keywords, and about messages from people you pick"
SETUP = "add your keywords or people in its settings"
CATEGORY = "Chat"
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "words": {
            "type": "string",
            "label": "Keywords",
            "description": "The words to look for, separated by commas",
            "default": "",
        },
        "people": {
            "type": "string",
            "label": "People",
            "description": "User IDs or usernames whose every message notifies you, separated by commas",
            "default": "",
        },
    },
)


def keywords():
    cfg = config(NAME)
    old = cfg.get("keywords")
    if isinstance(old, list):
        del cfg["keywords"]
        words = [k.strip() for k in old if isinstance(k, str)] + split(SETTINGS.store.words)
        cfg["words"] = ", ".join(dict.fromkeys(filter(None, words)))
        save_config(NAME, cfg)
    return split(SETTINGS.store.words)


def split(text):
    return [w.strip() for w in text.split(",") if w.strip()]


def place(msg):
    """Where it was written: " in #general, Some Server", or "" (a DM, or not seen yet)."""
    names = [oncord_guilds.channel_name(str(msg.get("channel_id"))), oncord_guilds.guild_name(str(msg.get("guild_id")))]
    return f" in #{names[0]}, {names[1]}" if msg.get("guild_id") and all(names) else ""


def hits(text, words):
    return [w for w in words if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", text, re.I)]


def listed(author):
    """By id or username, never by display name, which anyone can copy."""
    people = {p.lstrip("@").lower() for p in split(SETTINGS.store.people)}
    return bool(people & {str(author.get(key) or "").lower() for key in ("id", "username")})


EVENTS = ("MESSAGE_CREATE",)


def on_dispatch(event, data):
    if event != "MESSAGE_CREATE" or not isinstance(data, dict):
        return False
    author = data.get("author") or {}
    if author.get("id") in (my_id(), ONCORD_USER_ID) or author.get("bot") or blocked_people.wrote(data):
        return False
    found = hits(data.get("content") or "", keywords())
    if found or listed(author):
        text = (data.get("content") or "").replace("\n", " ")
        if len(text) > 300:
            text = text[:300] + "…"
        said = " " + ", ".join(found) if found else ""
        notify(f"{who(author)} wrote{said}{place(data)}: {text}")
    return False
