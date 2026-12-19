import re

from oncord_api import walk

NAME = "RevealSpoilers"
DESCRIPTION = "Reveal all spoilers in a message by Ctrl-clicking a spoiler, or in the chat with Ctrl+Shift-click"
ENABLED_BY_DEFAULT = False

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
        if end > start + 2:          # ||||: empty, not a spoiler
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
