# SPDX-License-Identifier: GPL-3.0-or-later
"""Fixes mentions that show as "@unknown-user".

Phoenix takes a mention's name from the message's `mentions` list, so whoever a <@id> means is added there; people
oncord hasn't seen as a stand-in user, since Phoenix opens no profile for someone it has never heard of. Your own id
is never added: it would turn into a ping.
"""

import re
import threading

from oncord_api import (
    DROP,
    MESSAGE_LISTS,
    MessageCopies,
    Recent,
    find_user,
    known_user,
    menu_update,
    message_hover,
    message_menu,
    my_id,
    send_event,
    top_messages,
    users_in,
)

NAME = "ValidUser"
DESCRIPTION = "Shows real names in unknown mentions when the mouse rests on the message"
CATEGORY = "Chat"
HOW = None  # it also shows by itself
RESTART_NEEDED = False

MENTION = re.compile(r"<@!?(\d{15,21})>")
PER_CLICK = 5  # unknown people looked up per click; one when the mouse rests on a message
KEEP_USERS = 5000
STAND_IN = {
    "username": "unknown-user",
    "global_name": None,
    "discriminator": "0",
    "avatar": None,
}  # no real name has a "-"
FIELDS = ("id", "username", "global_name", "avatar", "discriminator", "public_flags", "bot", "avatar_decoration_data")

users = Recent(KEEP_USERS)  # id -> small user object
failed = set()  # ids Discord won't show
guild_of = {}  # channel id -> server id
lock = threading.Lock()
copies = MessageCopies(lock)  # messages with a mention nobody is known for
waiting = Recent(1000)  # user id -> ids of those messages
stand_ins = Recent(KEEP_USERS)  # ids that have one


def small(u):
    return {k: u[k] for k in FIELDS if k in u}


def learn(u):
    """Remember a user. Messages that waited for the name are sent to Phoenix again."""
    if not isinstance(u, dict) or not u.get("id") or u.get("username") in (None, "", STAND_IN["username"]):
        return
    uid = str(u["id"])
    with lock:
        users[uid] = small(u)
        failed.discard(uid)
        stand_ins.pop(uid, None)
        msgs = [copies[i] for i in waiting.pop(uid, ()) if i in copies]
    for m in msgs:
        changed, unknown = fill(m)
        if changed:
            send_event("MESSAGE_UPDATE", clickable(m, unknown))
        menu_update("message", m["id"])
        menu_update("hover", m["id"])


def text_of(msg):
    parts = [msg.get("content") or ""]
    for e in msg.get("embeds") or []:
        if isinstance(e, dict):
            parts += [e.get("title") or "", e.get("description") or ""]
            parts += [f.get("value") or "" for f in e.get("fields") or [] if isinstance(f, dict)]
    return "\n".join(str(p) for p in parts)


def missing(msg):
    have = {str(u.get("id")) for u in msg.get("mentions") or [] if isinstance(u, dict)}
    me = str(my_id())
    out = []
    for uid in MENTION.findall(text_of(msg)):
        if uid not in have and uid != me and uid not in out:
            out.append(uid)
    return out


def fill(msg):
    """Add the users we know; returns (changed, ids still unknown)."""
    changed, unknown = False, []
    for uid in missing(msg):
        with lock:
            u = users.get(uid)
        u = u or small(known_user(uid) or {})
        if u:
            msg.setdefault("mentions", [])
            if not isinstance(msg["mentions"], list):
                msg["mentions"] = []
            msg["mentions"].append(dict(u))
            changed = True
        elif uid not in failed:
            unknown.append(uid)
    return changed, unknown


def clickable(msg, unknown):
    """The message with stand-ins for these people."""
    with lock:
        stand_ins.update(dict.fromkeys(unknown, True))
    return dict(msg, mentions=[*(msg.get("mentions") or []), *({"id": uid, **STAND_IN} for uid in unknown)])


def see(msg):
    changed, unknown = fill(msg)
    if unknown:
        mid = str(msg["id"])
        with lock:
            copies.put(msg)
            for uid in unknown:
                waiting[uid] = {*waiting.get(uid, ()), mid}
        menu_update("message", mid)
        menu_update("hover", mid)
        msg["mentions"] = clickable(msg, unknown)["mentions"]
    return changed or bool(unknown)


def nameless(mid):
    """The people in a waiting message whose name it still lacks."""
    with lock:
        msg = copies.get(str(mid))
        return [uid for uid in missing(msg) if uid not in failed] if msg else []


def show_names(_channel_id, message_id, most=PER_CLICK):
    """A click in the message's menu: look up the people it mentions."""
    hidden = 0
    for uid in nameless(message_id)[:most]:
        user, status, _answer = find_user(uid)
        if user:
            learn(user)
        elif status in (403, 404):
            failed.add(uid)
            hidden += 1
        else:
            return "Discord didn't answer. Try again in a moment."
    menu_update("message", message_id)
    menu_update("hover", message_id)
    return "Discord doesn't say who that is." if hidden else None


def on_hover(channel_id, message_id):
    """The mouse rests on the message. Phoenix doesn't say on which mention, so the first one without a name."""
    show_names(channel_id, message_id, most=1)


message_hover(NAME, "names", on_hover, when=lambda mid: bool(nameless(mid)))
message_menu(NAME, "names", "Show Mention Names", show_names, icon="At", when=lambda mid: bool(nameless(mid)))


def note_guild(msg):
    cid, gid = str(msg.get("channel_id")), msg.get("guild_id")
    if gid:
        guild_of[cid] = str(gid)
    elif cid in guild_of:
        msg["guild_id"] = guild_of[cid]  # Phoenix ignores a server message's update without it


def fix(node):
    for u in users_in(node):
        learn(u)
    changed = False
    for msg in top_messages(node):
        note_guild(msg)
        ref = msg.get("referenced_message")
        if isinstance(ref, dict):
            changed |= fill(ref)[0]  # a resend carries the reply, not this
        changed |= see(msg)
    return changed


def on_dispatch(event, data):
    if event in ("MESSAGE_CREATE", "MESSAGE_UPDATE") and isinstance(data, dict):
        return fix(data)
    if event == "GUILD_CREATE" and isinstance(data, dict):
        for c in (data.get("channels") or []) + (data.get("threads") or []):
            if isinstance(c, dict) and c.get("id"):
                guild_of[str(c["id"])] = str(data.get("id"))
    if event in (
        "READY",
        "READY_SUPPLEMENTAL",
        "GUILD_CREATE",
        "GUILD_MEMBER_ADD",
        "GUILD_MEMBER_UPDATE",
        "GUILD_MEMBERS_CHUNK",
        "PRESENCE_UPDATE",
        "RELATIONSHIP_ADD",
        "CHANNEL_CREATE",
    ):
        for u in users_in(data):
            learn(u)
    return False


def on_send(op, d):
    """Phoenix asks for the server profiles (op 8) of everyone in a message. Not for the stand-ins."""
    if op != 8 or not isinstance(d.get("user_ids"), list):
        return False
    with lock:
        kept = [uid for uid in d["user_ids"] if str(uid) not in stand_ins]
    if len(kept) == len(d["user_ids"]):
        return False
    d["user_ids"] = kept
    return True if kept else DROP


def on_response(req, data):
    if req.method == "GET" and MESSAGE_LISTS.match(req.oncord_path):
        return fix(data)
    if req.method == "GET" and req.oncord_path.startswith("/users/"):
        for u in users_in(data):
            learn(u)
    return False
