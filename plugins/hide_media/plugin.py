# SPDX-License-Identifier: GPL-3.0-or-later
"""Hides the attachments, embeds, stickers and components of a message.

The ids are in settings.json. Every copy of such a message is stripped on its way to Phoenix, also what is forwarded in
it. native.c draws "media hidden" after the author's name; a message drawn without its header has no label.
"""

import json
import threading

import chat_rows
from oncord_api import (
    MESSAGE_LISTS,
    Recent,
    api,
    config,
    fetch_message,
    is_message,
    message_menu,
    save_config,
    send_event,
    walk,
)

NAME = "HideMedia"
DESCRIPTION = "Hides the pictures, files and embeds of any message you choose"
CATEGORY = "Chat"
HOW = "Right-click the message, then oncord"
NATIVE = True
PARTLY_NATIVE = True
RESTART_NEEDED = False

MEDIA = ("attachments", "embeds", "sticker_items", "components")
MAX_HIDDEN = 1000  # past that the oldest is shown again

seen = Recent(2000)  # message id -> untouched copy, to send again
lock = threading.Lock()
ROW_TEXT = "media hidden"  # not LABEL: that would be the plugin's own name
COLOR = "949ba4"  # Discord's muted grey

FILE = chat_rows.ChatFile("hide-media")
FILE.option("color", COLOR)
_labels = {"written": None}


def hidden():
    return list(config(NAME).get("hidden") or [])


def write_labels():
    """Write native-hide-media.txt, if the list changed."""
    ids = hidden()
    with lock:
        if ids == _labels["written"]:
            return
        _labels["written"] = ids
    FILE.clear()
    for mid in ids:
        FILE.set(mid, ROW_TEXT)
    FILE.write()


def has_media(msg):
    if any(msg.get(k) for k in MEDIA):
        return True
    return any(has_media((s or {}).get("message") or {}) for s in msg.get("message_snapshots") or [])


def strip(msg):
    changed = False
    for k in MEDIA:
        if msg.get(k):
            msg[k] = []
            changed = True
    for s in msg.get("message_snapshots") or []:
        inner = (s or {}).get("message")
        if isinstance(inner, dict):
            changed |= strip(inner)
    return changed


def remember(msg):
    with lock:
        seen[str(msg["id"])] = json.loads(json.dumps(msg))


def fix(node):
    ids = set(hidden())

    def fn(d):
        if not is_message(d):
            return False
        remember(d)
        return strip(d) if str(d["id"]) in ids else False

    return walk(node, fn)


def on_dispatch(event, data):
    if event == "READY":
        write_labels()  # the saved list, once settings are loaded
    if event in ("MESSAGE_CREATE", "MESSAGE_UPDATE") and isinstance(data, dict):
        return fix(data)
    return False


def on_resend(event, data):
    """A copy that another plugin sends again."""
    return str(data.get("id")) in hidden() and strip(data)


def on_response(req, data):
    if req.method == "GET" and MESSAGE_LISTS.match(req.oncord_path):
        return fix(data)
    return False


def fetch(cid, mid):
    with lock:
        if mid in seen:
            return json.loads(json.dumps(seen[mid]))
    msg, _problem = fetch_message(cid, mid)
    if msg:
        remember(msg)
    return msg


def guild_of(cid, msg):
    """The message's server id, or None in a DM."""
    if msg.get("guild_id"):
        return str(msg["guild_id"])
    status, channel = api("GET", f"/channels/{cid}")
    return channel.get("guild_id") if status == 200 and isinstance(channel, dict) else None


def toggle(cid, mid):
    """Hide the media of message mid, or show it again. Returns what went wrong, or None."""
    ids = hidden()
    msg = fetch(cid, mid)
    hide = mid not in ids
    if hide:
        if msg and not has_media(msg):
            return "That message has no attachments, embeds or stickers."
        ids.append(mid)
    else:
        ids.remove(mid)
    cfg = config(NAME)
    cfg["hidden"] = ids[-MAX_HIDDEN:]
    save_config(NAME, cfg)
    write_labels()
    if not msg:
        done = "Media hidden." if hide else "Media shown."
        return done + " (Couldn't load the message: it changes when the channel is opened again.)"
    gid = guild_of(cid, msg)
    if gid:
        msg["guild_id"] = gid  # Phoenix ignores a server message's update without it
    msg.pop("reactions", None)  # Phoenix keeps its own
    if hide:
        strip(msg)
    send_event("MESSAGE_UPDATE", msg)
    return None


message_menu(NAME, "toggle", "Hide / Show Media", toggle, icon="EyeSlash")
