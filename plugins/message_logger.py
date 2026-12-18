from collections import OrderedDict

from oncord_api import DROP, my_id, send_event

NAME = "MessageLogger"
DESCRIPTION = "Keep deleted messages visible and show the old text of edits"
ENABLED_BY_DEFAULT = False
KEEP = 5000
cache = OrderedDict()


def remember(m):
    if not isinstance(m, dict) or "id" not in m or "content" not in m:
        return
    cache[m["id"]] = m
    cache.move_to_end(m["id"])
    while len(cache) > KEEP:
        cache.popitem(last=False)


def skip(m):
    a = m.get("author") or {}
    return a.get("bot") or a.get("id") == my_id()


def deleted_version(m):
    shown = {k: v for k, v in m.items() if k != "oncord_edits"}
    text = m.get("content") or ""
    shown["content"] = "🗑️ **deleted**" + ("\n" + text if text else "")
    return shown


def on_dispatch(event, data):
    if event == "MESSAGE_CREATE":
        remember(data)
    elif event == "MESSAGE_UPDATE" and isinstance(data, dict):
        old = cache.get(data.get("id"))
        new_text = data.get("content")
        if old and isinstance(new_text, str) and new_text != old.get("content") and not skip(old):
            history = old.get("oncord_edits", []) + [old.get("content") or ""]
            merged = dict(old, **data)
            merged["oncord_edits"] = history
            remember(merged)
            data["content"] = new_text + "".join("\n-# ✏️ was: " + h.replace("\n", " ") for h in history)
            return True
        if old:
            remember(dict(old, **data))
    elif event == "MESSAGE_DELETE" and isinstance(data, dict):
        m = cache.get(data.get("id"))
        if m and not skip(m):
            send_event("MESSAGE_UPDATE", deleted_version(m))
            return DROP
    elif event == "MESSAGE_DELETE_BULK" and isinstance(data, dict):
        ids = data.get("ids") or []
        known = [i for i in ids if i in cache and not skip(cache[i])]
        for i in known:
            send_event("MESSAGE_UPDATE", deleted_version(cache[i]))
        rest = [i for i in ids if i not in known]
        if not rest:
            return DROP
        if known:
            data["ids"] = rest
            return True
    return False


def on_response(req, data):
    if req.oncord_path.endswith("/messages") and isinstance(data, list):
        for m in data:
            if isinstance(m, dict) and m.get("id") not in cache:
                remember(m)
    return False
