# SPDX-License-Identifier: GPL-3.0-or-later

import collections
import json
import re
import threading
import time

from oncord_api import (
    APART_LISTS,
    MESSAGE_LISTS,
    Lookups,
    Recent,
    find_user,
    hold,
    later,
    my_id,
    send_event,
    top_messages,
    users_in,
)

NAME = "ValidUser"
DESCRIPTION = "Shows real names in mentions of people Discord hasn't loaded"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

MENTION = re.compile(r"<@!?(\d{15,21})>")
PER_MESSAGE = 5
PER_MINUTE = 10  # well under Discord's limits; oncord_api also caps all plugins together
KEEP_USERS = 5000
FIELDS = ("id", "username", "global_name", "avatar", "discriminator", "public_flags", "bot", "avatar_decoration_data")

users = Recent(KEEP_USERS)  # id -> small user object
failed = set()  # ids Discord won't show
waiting = collections.defaultdict(dict)
guild_of = {}  # channel id -> server id
lock = threading.Lock()
lookups = Lookups(lock, per_minute=PER_MINUTE)
_worker = []


def learn(u):
    if not isinstance(u, dict) or not u.get("id") or not u.get("username"):
        return
    small = {k: u[k] for k in FIELDS if k in u}
    with lock:
        users[str(u["id"])] = small


def text_of(msg):
    parts = [msg.get("content") or ""]
    for e in msg.get("embeds") or []:
        if isinstance(e, dict):
            parts += [e.get("title") or "", e.get("description") or ""]
            parts += [(f or {}).get("value") or "" for f in e.get("fields") or [] if isinstance(f, dict)]
    return "\n".join(str(p) for p in parts)


def missing(msg):
    have = {str((u or {}).get("id")) for u in msg.get("mentions") or [] if isinstance(u, dict)}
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
        if u:
            msg.setdefault("mentions", [])
            if not isinstance(msg["mentions"], list):
                msg["mentions"] = []
            msg["mentions"].append(dict(u))
            changed = True
        elif uid not in failed:
            unknown.append(uid)
    return changed, unknown


def is_message(d):
    return "content" in d and "channel_id" in d and "id" in d and "author" in d


def see(msg):
    changed, unknown = fill(msg)
    if not unknown:
        return changed
    copy = json.loads(json.dumps(msg))
    copy.pop("reactions", None)
    started = False
    with lock:
        for uid in unknown[:PER_MESSAGE]:
            if not waiting[uid]:
                lookups.add(uid)
            waiting[uid][str(msg["id"])] = copy
        if not _worker:
            _worker.append(threading.Thread(target=worker, daemon=True, name="oncord-validuser"))
            started = True
    if started:
        _worker[0].start()
    return changed


def lookup(uid):
    user, status, data = find_user(uid)
    if user:
        return user
    if status in (403, 404):
        return None
    if status == 429:
        time.sleep(min(float((data or {}).get("retry_after") or 1), 10))
    return "retry"


def resolve(uid):
    got = lookup(uid)
    if got == "retry":
        with lock:
            waiting.pop(uid, None)
        return
    if got is None:
        failed.add(uid)
        with lock:
            waiting.pop(uid, None)
        return
    learn(got)
    with lock:
        msgs = waiting.pop(uid, {})
    for m in msgs.values():
        changed, _ = fill(m)
        if changed:
            send_event("MESSAGE_UPDATE", m)


def worker():
    while True:
        resolve(lookups.next())
        time.sleep(0.3)


def known(uid):
    """Found, or no longer being asked (hold() stops waiting for it)."""
    with lock:
        return uid in users or uid in failed or uid not in waiting


def fill_held(msgs):
    hold(lookups, [uid for m in msgs for uid in missing(m)[:PER_MESSAGE]], resolve, known)
    changed = False
    for m in msgs:
        changed |= fill(m)[0]
    return changed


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
    for msg in top_messages(node, is_message):
        note_guild(msg)
        ref = msg.get("referenced_message")
        if isinstance(ref, dict):
            changed |= fill(ref)[0]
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


def on_response(req, data):
    if req.method == "GET" and MESSAGE_LISTS.match(req.oncord_path):
        changed = fix(data)
        msgs = [m for m in top_messages(data, is_message) if fill(m)[1]]
        if msgs and APART_LISTS.match(req.oncord_path):
            return later(lambda: fill_held(msgs) or changed)
        return changed
    if req.method == "GET" and req.oncord_path.startswith("/users/"):
        for u in users_in(data):
            learn(u)
    return False
