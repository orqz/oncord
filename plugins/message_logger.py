from collections import OrderedDict

from oncord_api import DROP, define_settings, id_list, my_id, send_event

NAME = "MessageLogger"
DESCRIPTION = "Temporarily logs deleted and edited messages."
ENABLED_BY_DEFAULT = False
KEEP = 5000
EPHEMERAL = 64

SETTINGS = define_settings(NAME, {
    "deleteStyle": {"type": "select", "label": "Delete style", "description": "The style of deleted messages",
                    "default": "text", "options": [("text", "Red text"), ("overlay", "Red overlay")]},
    "logDeletes": {"type": "bool", "label": "Log deletes", "description": "Whether to log deleted messages",
                   "default": True},
    "collapseDeleted": {"type": "bool", "label": "Collapse deleted",
                        "description": "Whether to collapse deleted messages, similar to blocked messages",
                        "default": False},
    "logEdits": {"type": "bool", "label": "Log edits", "description": "Whether to log edited messages",
                 "default": True},
    "logDeletedAttachments": {"type": "bool", "label": "Log deleted attachments",
                              "description": "Whether to log deleted attachments", "default": True},
    "inlineEdits": {"type": "bool", "label": "Inline edits",
                    "description": "Whether to display edit history as part of message content", "default": True},
    "ignoreBots": {"type": "bool", "label": "Ignore bots", "description": "Whether to ignore messages by bots",
                   "default": True},
    "ignoreSelf": {"type": "bool", "label": "Ignore self", "description": "Whether to ignore messages by yourself",
                   "default": False},
    "ignoreUsers": {"type": "string", "label": "Ignore users",
                    "description": "Comma-separated list of user IDs to ignore", "default": ""},
    "ignoreChannels": {"type": "string", "label": "Ignore channels",
                       "description": "Comma-separated list of channel IDs to ignore", "default": ""},
    "ignoreGuilds": {"type": "string", "label": "Ignore guilds",
                     "description": "Comma-separated list of guild IDs to ignore", "default": ""},
})

cache = OrderedDict()   # message id -> the message as Discord last sent it (its real content)
history = {}
channels = {}


def remember(m):
    if not isinstance(m, dict) or "id" not in m:
        return
    cache[m["id"]] = m
    cache.move_to_end(m["id"])
    while len(cache) > KEEP:
        old, _m = cache.popitem(last=False)
        history.pop(old, None)


def note_channel(c):
    if isinstance(c, dict) and c.get("id"):
        channels[c["id"]] = {"guild_id": c.get("guild_id") or channels.get(c["id"], {}).get("guild_id"),
                             "parent_id": c.get("parent_id")}


def note_guild(g):
    if not isinstance(g, dict):
        return
    for c in (g.get("channels") or []) + (g.get("threads") or []):
        if isinstance(c, dict):
            note_channel(dict(c, guild_id=c.get("guild_id") or g.get("id")))


def should_ignore(m, edit=False):
    s = SETTINGS.store
    a = m.get("author") or {}
    ch = channels.get(m.get("channel_id"), {})
    guild = m.get("guild_id") or ch.get("guild_id")
    ignore_channels = id_list(s.ignoreChannels)
    return bool(
        (s.ignoreBots and a.get("bot"))
        or (s.ignoreSelf and a.get("id") == my_id())
        or a.get("id") in id_list(s.ignoreUsers)
        or m.get("channel_id") in ignore_channels
        or (ch.get("parent_id") and ch.get("parent_id") in ignore_channels)
        or not (s.logEdits if edit else s.logDeletes)
        or (guild and guild in id_list(s.ignoreGuilds)))


def has_history(mid):
    h = history.get(mid)
    return bool(h and (h["deleted"] or h["edits"] or h["gone"]))


def subtext(text):
    lines = [line for line in (text or "").split("\n") if line.strip()] or [""]
    return "\n".join("-# " + line for line in lines)


def shown(m):
    """The message as Phoenix should show it: real content plus its history."""
    h = history.get(m.get("id"))
    out = dict(m)
    if not h:
        return out
    parts = []
    if SETTINGS.store.inlineEdits:
        parts += [subtext(e["content"]) + " (edited)" for e in h["edits"]]
    if m.get("content"):
        parts.append(m["content"])
    if h["deleted"]:
        parts.append("-# 🗑️ deleted")
    out["content"] = "\n".join(parts)
    if h["gone"]:
        have = {a.get("id") for a in out.get("attachments") or []}
        out["attachments"] = list(out.get("attachments") or []) + [a for a in h["gone"] if a.get("id") not in have]
    return out


def entry(mid):
    return history.setdefault(mid, {"edits": [], "deleted": False, "gone": []})


def on_update(data):
    old = cache.get(data.get("id"))
    if old is None:
        return False
    merged = dict(old, **data)
    if not should_ignore(merged, edit=True):
        new_text = data.get("content")
        if isinstance(new_text, str) and new_text != (old.get("content") or ""):
            entry(old["id"])["edits"].append({"timestamp": data.get("edited_timestamp"),
                                              "content": old.get("content") or ""})
        if SETTINGS.store.logDeletedAttachments and isinstance(data.get("attachments"), list):
            now = {a.get("id") for a in data["attachments"] if isinstance(a, dict)}
            gone = [a for a in old.get("attachments") or [] if isinstance(a, dict) and a.get("id") not in now]
            if gone:
                entry(old["id"])["gone"] += gone
    remember(merged)
    if not has_history(old["id"]):
        return False
    view = shown(merged)
    if "content" in data:
        data["content"] = view["content"]
    if "attachments" in data:
        data["attachments"] = view.get("attachments")
    return True


def on_delete(mid):
    m = cache.get(mid)
    if m is None or (m.get("flags") or 0) & EPHEMERAL or should_ignore(m):
        return False
    entry(mid)["deleted"] = True
    send_event("MESSAGE_UPDATE", shown(m))
    return True


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event == "READY":
        for g in data.get("guilds") or []:
            note_guild(g)
        return False
    if event == "GUILD_CREATE":
        note_guild(data)
        return False
    if event in ("CHANNEL_CREATE", "CHANNEL_UPDATE", "THREAD_CREATE", "THREAD_UPDATE"):
        note_channel(data)
        return False
    if event == "MESSAGE_CREATE":
        changed = False
        nonce = data.get("nonce")
        prev = cache.get(nonce) if isinstance(nonce, str) else None
        if (prev is not None and prev.get("id") != data.get("id")
                and (data.get("author") or {}).get("id") != my_id()):
            del data["nonce"]   # normalizeNonce: it must not replace the old message
            changed = True
        remember(data)
        if data.get("channel_id") and data.get("guild_id"):
            channels.setdefault(data["channel_id"], {"guild_id": data["guild_id"], "parent_id": None})
        return changed
    if event == "MESSAGE_UPDATE":
        return on_update(data)
    if event == "MESSAGE_DELETE":
        return DROP if on_delete(data.get("id")) else False
    if event == "MESSAGE_DELETE_BULK":
        ids = data.get("ids") or []
        rest = [i for i in ids if not on_delete(i)]
        if not rest:
            return DROP
        if len(rest) != len(ids):
            data["ids"] = rest
            return True
    return False


def on_response(req, data):
    """A channel's messages loaded again: put the history back."""
    path = req.oncord_path
    if not (path.startswith("/channels/") and path.endswith("/messages")) or not isinstance(data, list):
        return False
    cid = path.split("/")[2]
    changed = False
    for i, m in enumerate(data):
        if not isinstance(m, dict) or "id" not in m:
            continue
        remember(m)
        if has_history(m["id"]):
            data[i] = shown(m)
            changed = True
    page = [int(m["id"]) for m in data if isinstance(m, dict) and str(m.get("id", "")).isdigit()]
    query = getattr(req, "query", None) or {}
    newest = not any(k in query for k in ("before", "around"))
    if page or newest:
        lo, hi = (min(page), max(page)) if page else (0, 0)
        have = {m.get("id") for m in data if isinstance(m, dict)}
        added = False
        for mid, h in history.items():
            m = cache.get(mid)
            if (h["deleted"] and m is not None and m.get("channel_id") == cid and mid not in have
                    and mid.isdigit() and int(mid) >= lo and (int(mid) <= hi or newest)):
                data.append(shown(m))
                added = True
        if added:
            data.sort(key=lambda m: int(m["id"]) if str(m.get("id", "")).isdigit() else 0, reverse=True)
            changed = True
    return changed


def clear(mid):
    h = history.pop(mid, None)
    m = cache.get(mid)
    if not h or m is None:
        return False
    if h["deleted"]:
        cache.pop(mid, None)
        send_event("MESSAGE_DELETE", {"id": mid, "channel_id": m.get("channel_id"),
                                      **({"guild_id": m["guild_id"]} if m.get("guild_id") else {})})
    else:
        send_event("MESSAGE_UPDATE", dict(m))
    return True


def history_text(mid):
    m = cache.get(mid)
    h = history.get(mid)
    if m is None or not h or not h["edits"]:
        return f"No edit history logged for message `{mid}`."
    lines = [f"**Message Edit History** ({len(h['edits']) + 1} versions)"]
    versions = h["edits"] + [{"content": m.get("content") or "", "timestamp": m.get("edited_timestamp")}]
    for n, e in enumerate(versions, 1):
        when = f" (edited {e['timestamp']})" if e.get("timestamp") else ""
        lines.append(f"**{n}.**{when}\n> " + (e["content"] or "*(empty)*").replace("\n", "\n> "))
    return "\n".join(lines)


def on_command(args):
    words = args.split()
    if not words:
        return None
    if words[0].lower() == "clear":
        if len(words) >= 3:
            ids = [words[2]]
        else:
            ids = [i for i in list(history) if len(words) < 2 or (cache.get(i) or {}).get("channel_id") == words[1]]
        n = sum(clear(i) for i in ids)
        return f"Cleared the history of {n} message{'s' if n != 1 else ''}."
    if words[0].lower() == "history" and len(words) == 2:
        return history_text(words[1])
    return None
