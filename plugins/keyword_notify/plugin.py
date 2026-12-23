# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows a notice when someone else's message has one of your keywords. The list older versions kept is
moved to the setting."""

import re

import oncord_guilds
from oncord_api import ONCORD_USER_ID, config, define_settings, my_id, notify, save_config, who

NAME = "KeywordNotify"
DESCRIPTION = "Tells you when someone writes one of your keywords"
SETUP = "add your keywords in its settings"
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


def on_dispatch(event, data):
    if event != "MESSAGE_CREATE" or not isinstance(data, dict):
        return False
    author = data.get("author") or {}
    if author.get("id") in (my_id(), ONCORD_USER_ID) or author.get("bot"):
        return False
    found = hits(data.get("content") or "", keywords())
    if found:
        text = (data.get("content") or "").replace("\n", " ")
        if len(text) > 300:
            text = text[:300] + "…"
        notify("{} wrote {}{}: {}".format(who(author), ", ".join(found), place(data), text))
    return False
