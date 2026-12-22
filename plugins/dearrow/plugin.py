# SPDX-License-Identifier: GPL-3.0-or-later

import collections
import json
import re
import threading
import time

from oncord_api import Lookups, define_settings, download, send_event

NAME = "Dearrow"
DESCRIPTION = "Replaces clickbait YouTube titles and thumbnails with honest ones"
LABEL = "DeArrow"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False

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
    },
)

API = "https://sponsor.ajay.app/api/branding?videoID={}"
THUMB = "https://dearrow-thumb.ajay.app/api/v1/getThumbnail?videoID={}&time={}"
VIDEO = re.compile(r"youtube\.com/embed/([\w-]{11})")
MESSAGES = re.compile(r"^/channels/\d+/messages$")
KEEP = 2000
PAUSE = 120  # seconds without asking after DeArrow fails

answers = collections.OrderedDict()  # video id -> (title or None, thumbnail url or None)
waiting = collections.defaultdict(dict)
lock = threading.Lock()
lookups = Lookups(lock)
paused_until = [0.0]


def video_of(embed):
    if not isinstance(embed, dict) or (embed.get("provider") or {}).get("name") != "YouTube":
        return None
    m = VIDEO.search(str((embed.get("video") or {}).get("url") or ""))
    return m.group(1) if m else None


def tidy(title):
    """Drop the ">" DeArrow puts before words that mustn't be auto-formatted."""
    return re.sub(r"(^|\s)>(\S)", r"\1\2", title)


def lookup(vid):
    data = json.loads(download(API.format(vid), timeout=6).decode())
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
    """Change the YouTube embeds we have answers for. True if any changed. Call with lock held."""
    mode = str(SETTINGS.store.replaceElements)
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


def see(msg):
    if not isinstance(msg, dict) or not SETTINGS.store.dearrowByDefault:
        return False
    with lock:
        for e in msg.get("embeds") or []:
            vid = video_of(e)
            if vid and vid not in answers and msg.get("id") and msg.get("channel_id"):
                if not waiting[vid]:
                    lookups.add(vid)
                waiting[vid][msg["id"]] = json.loads(json.dumps(msg))
        changed = apply(msg)
    return changed


def worker():
    while True:
        vid = lookups.next()
        if time.time() < paused_until[0]:
            with lock:
                waiting.pop(vid, None)
            continue
        try:
            answer = lookup(vid)
        except Exception:
            paused_until[0] = time.time() + PAUSE
            with lock:
                waiting.pop(vid, None)
            continue
        with lock:
            answers[vid] = answer
            while len(answers) > KEEP:
                answers.popitem(last=False)
            msgs = waiting.pop(vid, {})
            redo = [m for m in msgs.values() if apply(m)]
        for m in redo:
            send_event("MESSAGE_UPDATE", m)
        time.sleep(0.2)


threading.Thread(target=worker, daemon=True, name="oncord-dearrow").start()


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
