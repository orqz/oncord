# SPDX-License-Identifier: GPL-3.0-or-later
"""A button on messages that hides their attachments, embeds, stickers and components, and shows them
again.

The ids are in settings.json. Every copy of such a message is stripped on its way to Phoenix, also what is forwarded in
it. Its stickers are left out by native.c: Phoenix takes no change to stickers, so stripped ones couldn't come back.
"Media hidden" stands under such a message. Where Phoenix can't show that, native.c draws it after the author's name;
a message drawn without its header has no label then.
"""

import json
import threading

import chat_rows
import oncord_native
from oncord_api import (
    MESSAGE_LISTS,
    Recent,
    api,
    config,
    fetch_message,
    is_message,
    menu_update,
    message_button,
    message_menu,
    message_note,
    save_config,
    send_event,
    walk,
)

NAME = "HideMedia"
DESCRIPTION = "Hides the pictures, files and embeds of any message you choose"
CATEGORY = "Chat"
HOW = None
NATIVE = True
PARTLY_NATIVE = True
RESTART_NEEDED = False

STICKERS = "sticker_items"
MEDIA = ("attachments", "embeds", "components")
MAX_HIDDEN = 1000  # past that the oldest is shown again

seen = Recent(2000)  # message id -> untouched copy, to send again
lock = threading.Lock()
NOTE = "Media hidden"
ROW_TEXT = "media hidden"  # not LABEL: that would be the plugin's own name
COLOR = "949ba4"  # Discord's muted grey

FILE = chat_rows.ChatFile("hide-media")
FILE.option("color", COLOR)
STICKER_FILE = chat_rows.ChatFile("hide-stickers")
_labels = {"written": None, "notes": set()}
with_media = Recent(5000)  # ids of messages that have something to hide


def hidden():
    return list(config(NAME).get("hidden") or [])


def hides_stickers():
    return oncord_native.plugin_active("hide-media")


def write_labels():
    """Hide their stickers and mark the hidden messages: a note under each, or native-hide-media.txt. Only if the list
    changed."""
    ids = hidden()
    with lock:
        if ids == _labels["written"]:
            return
        _labels["written"] = ids
        gone = _labels["notes"] - set(ids)
        _labels["notes"] = set(ids)
    # before the notes: they make Phoenix draw the messages again
    STICKER_FILE.clear()
    for mid in ids:
        STICKER_FILE.set(mid, "1")
    STICKER_FILE.write()
    message_note(NAME, gone, None)
    noted = message_note(NAME, ids, NOTE)
    FILE.clear()
    for mid in [] if noted else ids:
        FILE.set(mid, ROW_TEXT)
    FILE.write()


def has_media(msg):
    """Has it something this Phoenix can hide?"""
    if any(msg.get(k) for k in MEDIA) or msg.get(STICKERS) and hides_stickers():
        return True
    return any(has_media((s or {}).get("message") or {}) for s in msg.get("message_snapshots") or [])


def strip(msg, forwarded=False):
    changed = False
    for k in (*MEDIA, STICKERS) if forwarded else MEDIA:
        if msg.get(k):
            msg[k] = []
            changed = True
    for s in msg.get("message_snapshots") or []:
        inner = (s or {}).get("message")
        if isinstance(inner, dict):
            changed |= strip(inner, forwarded=True)
    return changed


def note(msg):
    """Has it a button? An edit without the lists says nothing new."""
    mid = str(msg["id"])
    if has_media(msg):
        with_media[mid] = True
    elif "attachments" in msg:
        with_media.pop(mid, None)
    menu_update("button", mid)


def can_hide(mid):
    return mid in with_media and mid not in hidden()


def remember(msg):
    with lock:
        seen[str(msg["id"])] = json.loads(json.dumps(msg))


def fix(node):
    ids = set(hidden())

    def fn(d):
        if not is_message(d):
            return False
        remember(d)
        note(d)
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
            if msg.get(STICKERS):
                return "This version of Discord doesn't let oncord hide stickers."
            return "That message has no attachments, embeds or stickers."
        ids.append(mid)
    else:
        ids.remove(mid)
    cfg = config(NAME)
    cfg["hidden"] = ids[-MAX_HIDDEN:]
    save_config(NAME, cfg)
    write_labels()
    menu_update("button", mid)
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


message_button(NAME, "hide", "Hide Media", toggle, icon="EyeSlash", when=can_hide)
message_button(NAME, "show", "Show Media", toggle, icon="Eye", when=lambda mid: mid in hidden())
message_menu(NAME, "toggle", "Hide / Show Media", toggle, icon="EyeSlash")
