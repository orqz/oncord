# SPDX-License-Identifier: GPL-3.0-or-later
"""Replaces the titles and thumbnails of YouTube embeds with DeArrow's (dearrow.ajay.app). A video not asked about yet
goes through as it is, and the message is sent to Phoenix again later."""

import json
import re
import threading
import time
import urllib.error

from logs import log
from oncord_api import (
    MessageCopies,
    OpenLookups,
    Recent,
    define_settings,
    download,
    menu_update,
    message_button,
    send_event,
)

NAME = "Dearrow"
DESCRIPTION = "Replaces YouTube titles and thumbnails, and sends the video IDs to DeArrow"
LABEL = "DeArrow"
CATEGORY = "Chat"

SETTINGS = define_settings(
    NAME,
    {
        "replaceElements": {
            "type": "select",
            "label": "Replace",
            "description": "Which parts of a YouTube preview change",
            "default": "0",
            "options": [("0", "Title and thumbnail"), ("1", "Titles"), ("2", "Thumbnails")],
        },
        "dearrowByDefault": {
            "type": "bool",
            "label": "Replace right away",
            "description": "Changes every video without waiting for you to ask",
            "default": True,
        },
        "hideButton": {
            "type": "bool",
            "label": "Hide the button",
            "description": "Leaves out the button on the message",
            "default": False,
            "on_change": lambda _value: menu_update("button", *originals),
        },
    },
)

API = "https://sponsor.ajay.app/api/branding?videoID={}"
THUMB = "https://dearrow-thumb.ajay.app/api/v1/getThumbnail?videoID={}&time={}"
VIDEO = re.compile(r"youtube\.com/embed/([\w-]{11})")
MESSAGES = re.compile(r"^/channels/\d+/messages$")
KEEP = 2000
PAUSE = 120  # seconds, after DeArrow fails

swapped = Recent(KEEP)  # ids of messages that show the opposite of "Replace right away"
answers = Recent(KEEP)  # video id -> (title or None, thumbnail url or None)
lock = threading.Lock()
originals = MessageCopies(lock)  # as Discord sent them
lookups = OpenLookups(NAME, lock)


def video_of(embed):
    if not isinstance(embed, dict) or (embed.get("provider") or {}).get("name") != "YouTube":
        return None
    m = VIDEO.search(str((embed.get("video") or {}).get("url") or ""))
    return m.group(1) if m else None


def tidy(title):
    """Drop the ">" DeArrow puts before words that mustn't be auto-formatted."""
    return re.sub(r"(^|\s)>(\S)", r"\1\2", title)


def lookup(vid):
    try:
        data = json.loads(download(API.format(vid), timeout=6).decode())
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise
        data = {}  # nobody sent anything for this video
    title = thumb = None
    t = (data.get("titles") or [None])[0]
    if isinstance(t, dict) and (t.get("votes") or 0) >= 0 and not t.get("original") and t.get("title"):
        title = tidy(t["title"])
    th = (data.get("thumbnails") or [None])[0]
    if (
        isinstance(th, dict)
        and (th.get("votes") or 0) >= 0
        and not th.get("original")
        and th.get("timestamp") is not None
    ):
        thumb = THUMB.format(vid, th["timestamp"])
    return title, thumb


def apply(msg):
    """True if any changed. Call with lock held."""
    mode = SETTINGS.store.replaceElements
    changed = False
    for e in msg.get("embeds") or []:
        vid = video_of(e)
        title, thumb = answers.get(vid, (None, None)) if vid else (None, None)
        if title and mode in ("0", "1") and e.get("title") != title:
            e["title"] = title
            changed = True
        if thumb and mode in ("0", "2") and isinstance(e.get("thumbnail"), dict) and e["thumbnail"].get("url") != thumb:
            e["thumbnail"] = dict(e["thumbnail"], url=thumb, proxy_url=thumb)
            changed = True
    return changed


def videos(msg):
    return [vid for vid in map(video_of, msg.get("embeds") or []) if vid]


def is_replaced(mid):
    return SETTINGS.store.dearrowByDefault != (mid in swapped)


def can_restore(mid):
    msg = originals.get(mid)
    return bool(
        msg
        and not SETTINGS.store.hideButton
        and is_replaced(mid)
        and any(any(answers.get(vid) or ()) for vid in videos(msg))
    )


def can_replace(mid):
    return mid in originals and not is_replaced(mid) and not SETTINGS.store.hideButton


def see(msg):
    """DeArrow is asked about the rest while the channel is open."""
    if not isinstance(msg, dict) or not msg.get("id") or not msg.get("channel_id") or not videos(msg):
        return False
    mid = str(msg["id"])
    changed = False
    with lock:
        originals.put(msg)
        if is_replaced(mid):
            for vid in videos(msg):
                if vid not in answers:
                    lookups.add(vid, msg)
            changed = apply(msg)
    menu_update("button", mid)
    return changed


def switch(_cid, mid):
    with lock:
        if mid not in originals:
            return "Open the channel again first."
        msg = json.loads(json.dumps(originals[mid]))
    if not is_replaced(mid):
        for vid in videos(msg):
            if vid not in answers:
                try:
                    answer = lookup(vid)
                except (OSError, ValueError, LookupError, TypeError) as e:
                    return f"DeArrow didn't answer ({e.__class__.__name__})."
                with lock:
                    answers[vid] = answer
        with lock:
            if not apply(msg):
                return "DeArrow has nothing else for that video."
    if swapped.pop(mid, None) is None:
        swapped[mid] = True
    menu_update("button", mid)
    send_event("MESSAGE_UPDATE", msg)
    return None


message_button(NAME, "original", "Show Original Title", switch, icon="Undo", when=can_restore)
message_button(NAME, "replace", "Show DeArrow Title", switch, icon="Redo", when=can_replace)


def worker():
    while True:
        vid = lookups.next()
        try:
            answer = lookup(vid)
        except Exception:
            log.exception("DeArrow: a lookup failed, the other videos wait %d seconds", PAUSE)
            with lock:
                lookups.done(vid)
            time.sleep(PAUSE)
            continue
        with lock:
            answers[vid] = answer
            waited = lookups.done(vid)
            redo = [m for m in waited if is_replaced(str(m["id"])) and apply(m)]
        menu_update("button", *(m["id"] for m in waited))
        for m in redo:
            send_event("MESSAGE_UPDATE", m)
        time.sleep(0.2)


threading.Thread(target=worker, daemon=True, name="oncord-dearrow").start()


EVENTS = ("MESSAGE_CREATE", "MESSAGE_UPDATE")


def on_dispatch(event, data):
    if event in ("MESSAGE_CREATE", "MESSAGE_UPDATE"):
        return see(data)
    return False


def on_response(req, data):
    if req.method == "GET" and MESSAGES.match(req.oncord_path) and isinstance(data, list):
        changed = False
        for m in data:
            changed |= see(m)
        return changed
    return False


def on_resend(event, data):
    if not is_replaced(str(data.get("id"))):
        return False
    with lock:
        return apply(data)
