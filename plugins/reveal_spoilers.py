import re

from oncord_api import walk

NAME = "RevealSpoilers"
DESCRIPTION = "Show spoilers (text and images) without clicking"
ENABLED_BY_DEFAULT = False

BARS = re.compile(r"\|\|(.+?)\|\|", re.S)
IS_SPOILER = 1 << 3


def reveal(msg):
    changed = False
    if isinstance(msg.get("content"), str) and "||" in msg["content"]:
        new = BARS.sub(r"\1", msg["content"])
        changed |= new != msg["content"]
        msg["content"] = new
    for a in msg.get("attachments") or []:
        if isinstance(a, dict):
            if str(a.get("filename", "")).startswith("SPOILER_"):
                a["filename"] = a["filename"][len("SPOILER_"):]
                changed = True
            if (a.get("flags") or 0) & IS_SPOILER:
                a["flags"] &= ~IS_SPOILER
                changed = True
    return changed


def is_message(d):
    return "content" in d and "channel_id" in d and "author" in d


def on_dispatch(event, data):
    if event in ("MESSAGE_CREATE", "MESSAGE_UPDATE"):
        return walk(data, lambda d: is_message(d) and reveal(d))


def on_response(req, data):
    if "/messages" in req.oncord_path:
        return walk(data, lambda d: is_message(d) and reveal(d))
