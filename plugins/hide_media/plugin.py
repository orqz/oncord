# SPDX-License-Identifier: GPL-3.0-or-later

import json
import re
import threading

import chat_rows
from oncord_api import MESSAGE_LISTS, Recent, api, config, fetch_message, message_menu, save_config, send_event, walk

NAME = "HideMedia"
DESCRIPTION = "Hides the pictures, files and embeds of any message you choose"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
NATIVE = True
RESTART_NEEDED = False

LINK = re.compile(r"\bhttps?://(?:www\.|ptb\.|canary\.)?discord(?:app)?\.com/channels/(@me|[0-9]+)/([0-9]+)/([0-9]+)")
MEDIA = ("attachments", "embeds", "sticker_items", "components")
MAX_HIDDEN = 1000
KEEP = 2000

seen = Recent(KEEP)  # message id -> untouched copy, to send again
lock = threading.Lock()
ROW_TEXT = "media hidden"
COLOR = "949ba4"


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


def is_message(d):
    return "content" in d and "channel_id" in d and "id" in d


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


def on_command(args):
    a = args.strip()
    cfg = config(NAME)
    ids = hidden()
    if a.lower() == "list":
        if not ids:
            return "No messages have their media hidden."
        return "Media hidden on {} message{}: {}".format(len(ids), "" if len(ids) == 1 else "s", ", ".join(ids[-20:]))
    if a.lower() == "clear":
        cfg["hidden"] = []
        save_config(NAME, cfg)
        write_labels()
        return "Media of every message is shown again (reopen the channels to see it)."
    m = LINK.search(a)
    if not m:
        return (
            None
            if not a
            else "Use: hidemedia <message link> (hide or show its media) · hidemedia list · hidemedia clear"
        )
    gid, cid, mid = m.groups()
    return toggle(gid, cid, mid)


def guild_of(cid, msg):
    if msg is not None and msg.get("guild_id"):
        return str(msg["guild_id"])
    status, ch = api("GET", f"/channels/{cid}")
    if status == 200 and isinstance(ch, dict):
        return str(ch["guild_id"]) if ch.get("guild_id") else "@me"
    return "@me"


def toggle(gid, cid, mid):
    cfg = config(NAME)
    ids = hidden()
    msg = fetch(cid, mid)
    if gid is None:
        gid = guild_of(cid, msg)
    if mid in ids:
        ids.remove(mid)
        hide = False
    else:
        if msg is not None and not has_media(msg):
            return "That message has no attachments, embeds or stickers."
        ids.append(mid)
        ids = ids[-MAX_HIDDEN:]
        hide = True
    cfg["hidden"] = ids
    save_config(NAME, cfg)
    write_labels()
    if msg is not None:
        out = json.loads(json.dumps(msg))
        if gid != "@me":
            out.setdefault("guild_id", gid)  # Phoenix ignores a server message's update without it
        out.pop("reactions", None)  # Phoenix keeps its own
        if hide:
            strip(out)
        send_event("MESSAGE_UPDATE", out)
    return ("Media hidden." if hide else "Media shown.") + (
        "" if msg is not None else " (Couldn't load the message: it changes when the channel is opened again.)"
    )


def menu_toggle(cid, mid):
    answer = toggle(None, cid, mid)
    return None if answer in ("Media hidden.", "Media shown.") else answer


message_menu(NAME, "toggle", "Hide / Show Media", menu_toggle, icon="EyeSlash")
