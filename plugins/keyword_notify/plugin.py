# SPDX-License-Identifier: GPL-3.0-or-later

import re

import oncord_guilds
from oncord_api import ONCORD_USER_ID, config, define_settings, my_id, notify, save_config, who

NAME = "KeywordNotify"
DESCRIPTION = "Tells you when someone writes one of your keywords"
SETUP = "add your keywords in its settings"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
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
    old = config(NAME).get("keywords")
    if isinstance(old, list):
        save_words([k for k in old if isinstance(k, str)] + SETTINGS.store.words.split(","))
    return [w.strip() for w in SETTINGS.store.words.split(",") if w.strip()]


def save_words(words):
    cfg = config(NAME)
    cfg.pop("keywords", None)
    cfg["words"] = ", ".join(dict.fromkeys(w.strip() for w in words if w.strip()))
    save_config(NAME, cfg)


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


def on_command(args):
    words = args.split(maxsplit=1)
    cmd = words[0].lower()
    current = keywords()
    if cmd == "list":
        return "Keywords: " + (", ".join(f"`{k}`" for k in current) if current else "none yet")
    if cmd in ("add", "remove") and len(words) == 2:
        k = words[1].strip()
        if cmd == "add" and k.lower() not in (c.lower() for c in current):
            current.append(k)
        if cmd == "remove":
            current = [c for c in current if c.lower() != k.lower()]
        save_words(current)
        return "Keywords: " + (", ".join(f"`{k}`" for k in current) or "none")
    if cmd in ("add", "remove"):
        return "Use `keywordnotify add <word>` or `keywordnotify remove <word>`."
    return None
