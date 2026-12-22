# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import MESSAGE_LISTS, walk

NAME = "ImageLink"
DESCRIPTION = "Keeps the link of a picture visible when it's the whole message"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

SIMPLE = ("image", "gifv")


def unhide(msg):
    text = msg.get("content")
    if not isinstance(text, str) or not text:
        return False
    changed = False
    for e in msg.get("embeds") or []:
        if not isinstance(e, dict) or e.get("type") not in SIMPLE:
            continue
        url = e.get("url")
        if isinstance(url, str) and url and "#" not in url and url in text:
            e["url"] = url + "#"
            changed = True
    return changed


def fix(node):
    return walk(node, lambda d: unhide(d) if "embeds" in d and "content" in d else False)


def on_dispatch(event, data):
    if event in ("MESSAGE_CREATE", "MESSAGE_UPDATE") and isinstance(data, dict):
        return fix(data)
    return False


def on_response(req, data):
    if req.method == "GET" and MESSAGE_LISTS.match(req.oncord_path):
        return fix(data)
    return False
