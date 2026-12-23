# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows "• she/her" after the author's name in chat.

Pronouns come from the profiles Phoenix itself loads (GET /users/{id}/profile); this plugin never asks for one. The
server profile's win over the global ones. When a profile arrives, that author's recent messages are sent to Phoenix
again, so their rows are rebuilt with the label.
"""

import json
import re
import threading
from urllib.parse import parse_qs, urlparse

import chat_rows
from oncord_api import (
    MESSAGE_LISTS,
    Recent,
    define_settings,
    fits,
    is_message,
    my_id,
    send_event,
    top_messages,
)

NAME = "UserMessagesPronouns"
DESCRIPTION = "Shows people's pronouns next to their name"
LABEL = "Pronouns in Chat"
CATEGORY = "Chat"
NATIVE = True
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "pronounsFormat": {
            "type": "select",
            "label": "Format",
            "description": "How the pronouns are written",
            "default": "LOWERCASE",
            "options": [("LOWERCASE", "Lowercase"), ("CAPITALIZED", "Capitalized")],
        },
        "showSelf": {
            "type": "bool",
            "label": "Show mine",
            "description": "Shows your own pronouns too",
            "default": True,
        },
    },
)

PROFILE = re.compile(r"^/users/(\d+|@me)/profile$")
USER_TYPES = (0, 19, 20, 23)  # default, reply, slash command, context menu command
SEP = "• "
COLOR = "949ba4"  # Discord's muted text grey
KEEP = 2000

global_pronouns = {}  # user id -> pronouns
guild_pronouns = {}  # (server id, user id) -> pronouns
guild_of = {}  # channel id -> server id
recent = Recent(KEEP)  # message id -> untouched copy
lock = threading.Lock()

FILE = chat_rows.ChatFile("pronouns")
FILE.option("color", COLOR)


def server_of(msg):
    cid = str(msg.get("channel_id"))
    if msg.get("guild_id"):
        guild_of[cid] = str(msg["guild_id"])
        return str(msg["guild_id"])
    return guild_of.get(cid)


def pronouns_for(msg):
    author = msg["author"]
    uid = str(author.get("id"))
    if author.get("bot") or msg.get("type", 0) not in USER_TYPES:
        return None
    if not SETTINGS.store.showSelf and uid == str(my_id()):
        return None
    gid = server_of(msg)
    p = (guild_pronouns.get((gid, uid)) if gid else None) or global_pronouns.get(uid)
    p = re.sub(r"\n+", "", (p or "").strip())
    if not p:
        return None
    return p.lower() if SETTINGS.store.pronounsFormat == "LOWERCASE" else p


def apply(msg):
    """Set the label of a message's header; True if it changed."""
    p = pronouns_for(msg)
    return FILE.set(msg["id"], SEP + p if p else None)


def remember(msg):
    with lock:
        copy = json.loads(json.dumps(msg))
        copy.pop("reactions", None)
        recent[str(msg["id"])] = copy


def handle(node):
    changed = False
    for msg in top_messages(node):
        server_of(msg)
        remember(msg)
        changed |= apply(msg)
    if changed:
        FILE.write()
    return False


def learn(uid, gid, data):
    """Note the pronouns of a profile answer; True if they changed."""
    before = (global_pronouns.get(uid), guild_pronouns.get((gid, uid)))
    up = data.get("user_profile")
    if isinstance(up, dict):
        if up.get("pronouns") and fits(up, "pronouns"):
            global_pronouns[uid] = up["pronouns"]
        else:
            global_pronouns.pop(uid, None)
    gp = data.get("guild_member_profile")
    if gid:
        if isinstance(gp, dict) and gp.get("pronouns") and fits(gp, "pronouns"):
            guild_pronouns[(gid, uid)] = gp["pronouns"]
        else:
            guild_pronouns.pop((gid, uid), None)
    return before != (global_pronouns.get(uid), guild_pronouns.get((gid, uid)))


def resend(uid):
    with lock:
        mine = [json.loads(json.dumps(m)) for m in recent.values() if str(m["author"].get("id")) == uid]
    mine = mine[-50:]
    changed = False
    for m in mine:
        changed |= apply(m)  # pronouns that were removed go away too
    if changed:
        FILE.write()
    for m in mine:
        if not m.get("guild_id") and guild_of.get(str(m["channel_id"])):
            m["guild_id"] = guild_of[str(m["channel_id"])]  # Phoenix ignores a server message's update without it
        send_event("MESSAGE_UPDATE", m)


def on_dispatch(event, data):
    if event in ("MESSAGE_CREATE", "MESSAGE_UPDATE") and is_message(data):
        return handle(data)
    return False


def on_response(req, data):
    if req.method != "GET":
        return False
    m = PROFILE.match(req.oncord_path)
    if m and isinstance(data, dict):
        uid = m.group(1)
        if uid == "@me":
            uid = str(my_id() or (data.get("user") or {}).get("id"))
        gid = (parse_qs(urlparse(req.path).query).get("guild_id") or [None])[0]
        if learn(uid, gid, data):
            resend(uid)
        return False
    if MESSAGE_LISTS.match(req.oncord_path):
        return handle(data)
    return False
