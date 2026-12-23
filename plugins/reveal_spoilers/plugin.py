# SPDX-License-Identifier: GPL-3.0-or-later
"""Opens the spoilers in other people's messages before you see them.

The marks are ||text|| (not inside code), the SPOILER_ prefix of a file name and an attachment's flag 8. Your own
messages keep theirs: the edit box is filled from the same text, so an edit would remove them for everyone.
"""

import re

from oncord_api import is_message, someone_else, walk

NAME = "RevealSpoilers"
DESCRIPTION = "Shows other people's messages with their spoilers already open"
CATEGORY = "Chat"

IS_SPOILER = 1 << 3
# Discord's code: ```fenced```, ``double`` and `single` backtick spans
CODE = re.compile(r"```.+?```|``.+?``|`[^`]+`", re.S)


def unspoil(text):
    """Remove the || pairs of every spoiler outside code."""
    code = [m.span() for m in CODE.finditer(text)]

    def in_code(i):
        return any(a <= i < b for a, b in code)

    bars, i = [], 0
    while True:
        i = text.find("||", i)
        if i < 0:
            break
        if in_code(i):
            i = next(b for a, b in code if a <= i < b)
            continue
        bars.append(i)
        i += 2
    drop, k = set(), 0
    while k + 1 < len(bars):
        start, end = bars[k], bars[k + 1]
        if end > start + 2:  # ||||: empty, not a spoiler
            drop.update((start, end))
            k += 2
        else:
            k += 1
    if not drop:
        return text
    out, last = [], 0
    for p in sorted(drop):
        out.append(text[last:p])
        last = p + 2
    out.append(text[last:])
    return "".join(out)


def reveal(msg):
    changed = False
    if isinstance(msg.get("content"), str) and "||" in msg["content"]:
        new = unspoil(msg["content"])
        changed |= new != msg["content"]
        msg["content"] = new
    for a in msg.get("attachments") or []:
        if isinstance(a, dict):
            if str(a.get("filename", "")).startswith("SPOILER_"):
                a["filename"] = a["filename"][len("SPOILER_") :]
                changed = True
            if (a.get("flags") or 0) & IS_SPOILER:
                a["flags"] &= ~IS_SPOILER
                changed = True
    return changed


def reveal_theirs(d):
    return is_message(d) and someone_else(d["author"].get("id")) and reveal(d)


def on_dispatch(event, data):
    if event in ("MESSAGE_CREATE", "MESSAGE_UPDATE"):
        return walk(data, reveal_theirs)


def on_response(req, data):
    if "/messages" in req.oncord_path:
        return walk(data, reveal_theirs)
