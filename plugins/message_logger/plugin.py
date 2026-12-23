# SPDX-License-Identifier: GPL-3.0-or-later
"""Keeps deleted messages and the earlier text of edited ones.

A MESSAGE_DELETE of a logged message reaches Phoenix as a MESSAGE_UPDATE. Old versions go above the new text as subtext,
but not on your own messages: the edit box is filled from it, so your next edit would post them.

The log is only in memory; native-message-logger.txt has ids and counts, never text. Phoenix sends "+:emoji:" as a
reaction to the newest message it shows; if that is one we kept, it is stopped.
"""

import re
import threading
from collections import OrderedDict
from datetime import datetime

import oncord_guilds
import oncord_native
import paths
from files import write_atomic
from oncord_api import (
    DROP,
    EPHEMERAL,
    SEND_MESSAGE,
    block,
    define_settings,
    fits,
    id_list,
    json_body,
    local_message,
    menu_update,
    message_menu,
    my_id,
    notify,
    send_event,
    server_menu,
    someone_else,
    user_menu,
)

NAME = "MessageLogger"
DESCRIPTION = "Keeps deleted messages and the earlier text of edited ones"
CATEGORY = "Chat"
HOW = None  # it also shows by itself
NATIVE = True
PARTLY_NATIVE = True
KEEP = 5000
# Phoenix makes a message's text and colours again only when something in it is different. These flags, which
# Discord doesn't use, make a deleted one different, one for each way it is drawn.
LOOKS = {"text": 1 << 29, "overlay": 1 << 30}
FOLDED = 1 << 28
EVENTS = ("MESSAGE_CREATE", "MESSAGE_UPDATE", "MESSAGE_DELETE", "MESSAGE_DELETE_BULK")


def _look_changed(_value):
    with lock:
        for mid in filter(is_deleted, list(history)):
            show_again(mid)


SETTINGS = define_settings(
    NAME,
    {
        "deleteStyle": {
            "type": "select",
            "label": "Delete style",
            "description": "How a deleted message is shown",
            "default": "text",
            "options": [("text", "Red text"), ("overlay", "Red overlay")],
            "on_change": _look_changed,
        },
        "logDeletes": {
            "type": "bool",
            "label": "Keep deleted messages",
            "description": "Leaves deleted messages where they were",
            "default": True,
        },
        "collapseDeleted": {
            "type": "bool",
            "label": "Collapse deleted",
            "description": "Folds deleted messages away the way blocked ones are",
            "default": False,
            "on_change": _look_changed,
        },
        "logEdits": {
            "type": "bool",
            "label": "Keep edits",
            "description": "Remembers the earlier text of edited messages",
            "default": True,
        },
        "logDeletedAttachments": {
            "type": "bool",
            "label": "Keep deleted files",
            "description": "Leaves the files of deleted messages visible",
            "default": True,
        },
        "inlineEdits": {
            "type": "bool",
            "label": "Show edits in the message",
            "description": "Writes the earlier versions into other people's messages",
            "default": True,
        },
        "ignoreBots": {
            "type": "bool",
            "label": "Ignore bots",
            "description": "Skips messages from bots",
            "default": True,
        },
        "ignoreSelf": {
            "type": "bool",
            "label": "Ignore my messages",
            "description": "Skips your own messages",
            "default": False,
        },
        "ignoreUsers": {
            "type": "string",
            "label": "Ignore people",
            "description": "User IDs to skip, separated by commas",
            "default": "",
        },
        "ignoreChannels": {
            "type": "string",
            "label": "Ignore channels",
            "description": "Channel IDs to skip, separated by commas",
            "default": "",
        },
        "ignoreGuilds": {
            "type": "string",
            "label": "Ignore servers",
            "description": "Server IDs to skip, separated by commas",
            "default": "",
        },
    },
)

cache = OrderedDict()  # message id -> the message as Discord last sent it (its real content)
# message id -> {"edits": [{"timestamp" (when written), "content"}], "deleted": bool, "gone": [attachment],
# "plain": bool (highlight off)}
history = {}
lock = threading.RLock()  # menu clicks come from threads of their own

STATE = paths.config_dir() / "native-message-logger.txt"


def write_state(on=True):
    """For native.c. Written before the message is sent to Phoenix, which draws a row once and keeps it."""
    lines = []
    with lock:
        for mid, h in history.items() if on else ():
            if h["deleted"] or h["edits"]:
                flags = "d" * h["deleted"] + "h" * h["plain"] or "-"
                lines.append(f"{mid}\t{cache[mid].get('channel_id')}\t{flags}\t{len(h['edits'])}\n")
        try:
            write_atomic(STATE, "".join(lines))
        except OSError:
            pass  # the next change writes it again


def place(m):
    """(server id, None) of a message, or (None, the other person's id) in a DM."""
    ch = oncord_guilds.channel(m.get("channel_id")) or {}
    guild = m.get("guild_id") or ch.get("guild_id")
    people = ch.get("recipients") or []
    return guild, people[0].get("id") if not guild and ch.get("type") == 1 and people else None


def history_changed(messages):
    write_state()
    menu_update("message", *(m["id"] for m in messages))
    places = {place(m) for m in messages}
    menu_update("server", *{guild for guild, _person in places})
    menu_update("user", *{person for _guild, person in places})


def remember(m):
    if not isinstance(m.get("id"), str) or not fits(m, "channel_id", "guild_id", "content", "author", "attachments"):
        return
    forgotten = []
    with lock:
        cache[m["id"]] = m
        cache.move_to_end(m["id"])
        while len(cache) > KEEP:
            old, gone = cache.popitem(last=False)
            if history.pop(old, None):
                forgotten.append(gone)
    if forgotten:
        history_changed(forgotten)


def should_ignore(m, edit=False):
    s = SETTINGS.store
    a = m.get("author") or {}
    ch = oncord_guilds.channel(m.get("channel_id")) or {}
    guild, _person = place(m)
    ignore_channels = id_list(s.ignoreChannels)
    return bool(
        (s.ignoreBots and a.get("bot"))
        or (s.ignoreSelf and a.get("id") == my_id())
        or a.get("id") in id_list(s.ignoreUsers)
        or m.get("channel_id") in ignore_channels
        or (ch.get("parent_id") and ch.get("parent_id") in ignore_channels)
        or not (s.logEdits if edit else s.logDeletes)
        or (guild and guild in id_list(s.ignoreGuilds))
    )


def has_history(mid):
    h = history.get(mid)
    return bool(h and (h["deleted"] or h["edits"] or h["gone"]))


def is_deleted(mid):
    h = history.get(mid)
    return bool(h and h["deleted"])


def has_edits(mid):
    h = history.get(mid)
    return bool(h and h["edits"])


def logged(where):
    """The ids of the messages with history for which where(message) is true."""
    with lock:
        return [mid for mid in history if has_history(mid) and where(cache[mid])]


def subtext(text):
    lines = [line for line in (text or "").split("\n") if line.strip()] or [""]
    return "\n".join("-# " + line for line in lines)


def shown(m):
    """The message as Phoenix should show it: real content plus its history."""
    h = history.get(m.get("id"))
    out = dict(m)
    if not h or not (h["deleted"] or someone_else((m.get("author") or {}).get("id"))):
        return out
    parts = []
    if SETTINGS.store.inlineEdits:
        parts += [subtext(e["content"]) + " (edited)" for e in h["edits"]]
    if m.get("content"):
        parts.append(m["content"])
    if h["deleted"] and not h["plain"] and not oncord_native.plugin_active("message-logger"):
        parts.append("-# 🗑️ deleted")
    out["content"] = "\n".join(parts)
    if h["deleted"]:
        out["flags"] = m.get("flags") or 0
        if not h["plain"]:
            out["flags"] |= LOOKS[SETTINGS.store.deleteStyle]
        if SETTINGS.store.collapseDeleted:
            out["flags"] |= FOLDED
    if h["gone"]:
        have = {a.get("id") for a in out.get("attachments") or []}
        out["attachments"] = list(out.get("attachments") or []) + [a for a in h["gone"] if a.get("id") not in have]
    return out


def entry(mid):
    return history.setdefault(mid, {"edits": [], "deleted": False, "gone": [], "plain": False})


def show_again(mid):
    """Phoenix draws the message anew. Without its reactions: ours may be old, Phoenix keeps its own."""
    view = shown(cache[mid])
    view.pop("reactions", None)
    send_event("MESSAGE_UPDATE", view)


def on_resend(event, data):
    """Another plugin sends a message again: it keeps its history and looks."""
    with lock:
        mid = data.get("id")
        if event != "MESSAGE_UPDATE" or mid not in cache or not has_history(mid):
            return False
        view = shown(cache[mid])
        data["content"] = view.get("content")
        ours = FOLDED | LOOKS["text"] | LOOKS["overlay"]  # its copy may have them from before
        data["flags"] = (data.get("flags") or 0) & ~ours | (view.get("flags") or 0)
        have = {a.get("id") for a in data.get("attachments") or []}
        gone = {a.get("id") for a in history[mid]["gone"]}
        back = [a for a in view.get("attachments") or [] if a.get("id") in gone - have]
        if back:
            data["attachments"] = list(data.get("attachments") or []) + back
    return True


def on_update(data):
    old = cache.get(data.get("id"))
    if old is None:
        return False
    merged = dict(old, **data)
    changed = False
    if not should_ignore(merged, edit=True):
        new_text = data.get("content")
        if isinstance(new_text, str) and new_text != (old.get("content") or ""):
            entry(old["id"])["edits"].append(
                {"timestamp": old.get("edited_timestamp") or old.get("timestamp"), "content": old.get("content") or ""}
            )
            changed = True
        if SETTINGS.store.logDeletedAttachments and isinstance(data.get("attachments"), list):
            now = {a.get("id") for a in data["attachments"] if isinstance(a, dict)}
            gone = [a for a in old.get("attachments") or [] if isinstance(a, dict) and a.get("id") not in now]
            if gone:
                entry(old["id"])["gone"] += gone
                changed = True
    remember(merged)
    if changed:
        history_changed([merged])
    if not has_history(old["id"]):
        return False
    view = shown(merged)
    if "content" in data:
        data["content"] = view["content"]
    if "attachments" in data:
        data["attachments"] = view.get("attachments")
    return True


def on_delete(ids):
    """The ids we keep: their delete must not reach Phoenix."""
    kept = []
    for mid in ids:
        m = cache.get(mid)
        if m is not None and not (m.get("flags") or 0) & EPHEMERAL and not should_ignore(m):
            entry(mid)["deleted"] = True
            kept.append(mid)
    if kept:
        history_changed([cache[mid] for mid in kept])
        for mid in kept:
            show_again(mid)
    return kept


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    with lock:
        return _on_dispatch(event, data)


def _on_dispatch(event, data):
    if event == "MESSAGE_CREATE":
        changed = False
        nonce = data.get("nonce")
        prev = cache.get(nonce) if isinstance(nonce, str) else None
        if prev is not None and prev.get("id") != data.get("id") and (data.get("author") or {}).get("id") != my_id():
            del data["nonce"]  # normalizeNonce: it must not replace the old message
            changed = True
        remember(data)
        return changed
    if event == "MESSAGE_UPDATE":
        return on_update(data)
    if event == "MESSAGE_DELETE":
        return DROP if on_delete([data.get("id")]) else False
    if event == "MESSAGE_DELETE_BULK":
        ids = data.get("ids") or []
        kept = on_delete(ids)
        rest = [i for i in ids if i not in kept]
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
    with lock:
        return _put_back(path.split("/")[2], req.query, data)


def _put_back(cid, query, data):
    changed = False
    for i, m in enumerate(data):
        if not isinstance(m, dict) or "id" not in m:
            continue
        remember(m)
        if has_history(m["id"]):
            data[i] = shown(m)
            changed = True
    page = [int(m["id"]) for m in data if isinstance(m, dict) and str(m.get("id", "")).isdigit()]
    newest = not any(k in query for k in ("before", "around"))
    if page or newest:
        lo, hi = (min(page), max(page)) if page else (0, 0)
        have = {m.get("id") for m in data if isinstance(m, dict)}
        added = False
        for mid, h in history.items():
            m = cache[mid]
            if (
                h["deleted"]
                and m.get("channel_id") == cid
                and mid not in have
                and mid.isdigit()
                and int(mid) >= lo
                and (int(mid) <= hi or newest)
            ):
                data.append(shown(m))
                added = True
        if added:
            data.sort(key=lambda m: int(m["id"]) if str(m.get("id", "")).isdigit() else 0, reverse=True)
            changed = True
    return changed


DELETED = "That message was deleted, so nothing was sent to Discord."
DELETED_REACTION = DELETED + " To react to the one before it, clear this one's history first."
ABOUT_MESSAGE = re.compile(r"^/channels/\d+/(messages|pins|messages/pins)/(\d+)(/.*)?$")


def on_request(req):
    """Discord no longer has a deleted message, so what you do with one stays here."""
    m = ABOUT_MESSAGE.match(req.oncord_path)
    if m:
        kind, mid, rest = m.groups()
        # an ack only says how far you have read, and works with any id
        if not is_deleted(mid) or rest == "/ack":
            return None
        if req.method == "DELETE" and kind == "messages" and not rest:
            clear([mid])
            return block()
        if req.method == "GET":
            return refuse()
        return refuse(DELETED_REACTION if (rest or "").startswith("/reactions/") else DELETED)
    if req.method == "POST" and SEND_MESSAGE.match(req.oncord_path):
        body = json_body(req)
        about = body.get("message_reference") if isinstance(body, dict) else None
        if isinstance(about, dict) and is_deleted(str(about.get("message_id"))):
            return refuse(DELETED)
    return None


def refuse(tell=None):
    if tell:
        notify(tell)
    return block(404, {"message": tell or DELETED, "code": 10008})  # Discord's "unknown message"


def clear(ids):
    """Forget these messages' history: a deleted one goes away, an edited one shows its current text.
    Returns how many had any."""
    with lock:
        cleared = [(cache[mid], history.pop(mid)) for mid in ids if has_history(mid)]
        for m, h in cleared:
            if h["deleted"]:
                cache.pop(m["id"])
        if cleared:
            history_changed([m for m, _h in cleared])
    for m, h in cleared:
        if h["deleted"]:
            guild, _person = place(m)
            gone = {"id": m["id"], "channel_id": m.get("channel_id")}
            send_event("MESSAGE_DELETE", dict(gone, guild_id=guild) if guild else gone)
        else:
            send_event("MESSAGE_UPDATE", {k: v for k, v in m.items() if k != "reactions"})
    return len(cleared)


def cleared_text(n):
    return f"Cleared the history of {n} message{'s' if n != 1 else ''}."


PAGE = 1900  # characters of history in one message
LINE = 1500


def at(timestamp):
    """As Discord shows it, in your own time zone."""
    try:
        return f" <t:{int(datetime.fromisoformat(timestamp).timestamp())}:f>"
    except (TypeError, ValueError):
        return ""


def history_pages(mid):
    """Every version with its time, as one or more messages."""
    with lock:
        if not has_edits(mid):
            return []
        m = cache[mid]
        versions = history[mid]["edits"] + [
            {"content": m.get("content"), "timestamp": m.get("edited_timestamp") or m.get("timestamp")}
        ]
    pages = [f"**{len(versions)} versions of this message**"]
    for n, version in enumerate(versions, 1):
        lines = [f"**{n}.**{at(version['timestamp'])}"]
        for line in (version["content"] or "*(empty)*").split("\n"):
            lines += ["> " + line[i : i + LINE] for i in range(0, len(line) or 1, LINE)]
        for line in lines:
            if len(pages[-1]) + len(line) >= PAGE:
                pages.append(line)
            else:
                pages[-1] += "\n" + line
    return pages


def on_switch(on):
    write_state(on)


def menu_clear(_cid, mid):
    clear([mid])


def menu_highlight(_cid, mid):
    with lock:
        if not is_deleted(mid):
            return
        history[mid]["plain"] = not history[mid]["plain"]
        write_state()
        show_again(mid)


def menu_history(cid, mid):
    pages = history_pages(mid)
    if not pages:
        return f"No edit history logged for message `{mid}`."
    for page in pages:
        send_event("MESSAGE_CREATE", local_message(cid, page))
    return "The versions are at the bottom of this channel. Only you see them."


def in_dm(uid):
    return logged(lambda m: place(m)[1] == uid)


def in_server(gid):
    return logged(lambda m: place(m)[0] == gid)


message_menu(NAME, "history", "Message Edit History", menu_history, icon="Clock", when=has_edits)
message_menu(NAME, "highlight", "Toggle Deleted Highlight", menu_highlight, icon="Eye", when=is_deleted)
message_menu(NAME, "clear", "Clear Message History", menu_clear, icon="PaperClock", when=has_history)
user_menu(
    NAME,
    "clear",
    "Clear Message Log",
    lambda uid, _gid: cleared_text(clear(in_dm(uid))),
    icon="PaperClock",
    when=lambda uid: bool(in_dm(uid)),
)
server_menu(
    NAME,
    "clear",
    "Clear Message Log",
    lambda gid: cleared_text(clear(in_server(gid))),
    when=lambda gid: bool(in_server(gid)),
)

if STATE.exists():
    write_state()  # from an earlier run, whose messages are forgotten
