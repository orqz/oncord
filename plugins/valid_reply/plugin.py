# SPDX-License-Identifier: GPL-3.0-or-later

import collections
import json
import threading
import time

from oncord_api import APART_LISTS, MESSAGE_LISTS, Lookups, Recent, api, hold, later, send_event, top_messages

NAME = "ValidReply"
DESCRIPTION = "Fills in replies that Discord shows without their message"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

FORWARD = 1
PER_MINUTE = 10  # well under Discord's limits; oncord_api also caps all plugins together
KEEP = 100

cache = Recent(KEEP)  # message id -> message, or None (deleted)
waiting = collections.defaultdict(dict)
guild_of = {}
lock = threading.Lock()
lookups = Lookups(lock, per_minute=PER_MINUTE)
_worker = []


def is_message(d):
    return isinstance(d, dict) and "content" in d and "channel_id" in d and "id" in d


def wanted(msg):
    """(channel id, message id) of the original a reply lacks, or None."""
    ref = msg.get("message_reference")
    if not isinstance(ref, dict) or not ref.get("message_id") or "referenced_message" in msg:
        return None
    if ref.get("type") == FORWARD or msg.get("message_snapshots"):
        return None
    return str(ref.get("channel_id") or msg["channel_id"]), str(ref["message_id"])


def plain(orig):
    out = json.loads(json.dumps(orig))
    out.pop("referenced_message", None)
    return out


def keep(mid, msg):
    with lock:
        cache[mid] = msg


def see(msg, page=None):
    want = wanted(msg)
    cid = str(msg.get("channel_id"))
    if msg.get("guild_id"):
        guild_of[cid] = str(msg["guild_id"])
    if not want:
        return False
    rcid, rmid = want
    orig = (page or {}).get(rmid)
    if orig is not None:
        msg["referenced_message"] = plain(orig)
        return True
    with lock:
        if rmid in cache:
            msg["referenced_message"] = None if cache[rmid] is None else plain(cache[rmid])
            return True
        copy = json.loads(json.dumps(msg))
        copy.pop("reactions", None)
        if not copy.get("guild_id") and cid in guild_of:
            copy["guild_id"] = guild_of[cid]  # Phoenix ignores a server message's update without it
        if not waiting[want]:
            lookups.add(want)
        waiting[want][str(msg["id"])] = copy
        start = not _worker
        if start:
            _worker.append(threading.Thread(target=worker, daemon=True, name="oncord-validreply"))
    if start:
        _worker[0].start()
    return False


def lookup(cid, mid):
    """The message, None (deleted / not shown) or "retry"."""
    status, data = api("GET", f"/channels/{cid}/messages?limit=1&around={mid}")
    if status == 200 and isinstance(data, list):
        return next((m for m in data if isinstance(m, dict) and str(m.get("id")) == mid), None)
    if status in (403, 404):
        return None
    if status == 429:
        time.sleep(min(float((data or {}).get("retry_after") or 1), 10))
    return "retry"


def resolve(key):
    got = lookup(*key)
    with lock:
        msgs = waiting.pop(key, {})
    if got != "retry":
        keep(key[1], got)
        for m in msgs.values():
            m["referenced_message"] = None if got is None else plain(got)
            send_event("MESSAGE_UPDATE", m)


def worker():
    while True:
        resolve(lookups.next())
        time.sleep(0.3)


def known(key):
    """Found, or no longer being asked (hold() stops waiting for it)."""
    with lock:
        return key[1] in cache or key not in waiting


def fill_held(msgs):
    keys = [wanted(m) for m in msgs]
    hold(lookups, keys, resolve, known)
    changed = False
    for m in msgs:
        changed |= see(m)
    return changed


def on_dispatch(event, data):
    if event in ("MESSAGE_CREATE", "MESSAGE_UPDATE") and is_message(data):
        return see(data)
    return False


def on_response(req, data):
    if req.method != "GET" or not MESSAGE_LISTS.match(req.oncord_path):
        return False
    msgs = top_messages(data, is_message)
    page = {str(m["id"]): m for m in msgs}
    changed = False
    for m in msgs:
        changed |= see(m, page)
    missing = [m for m in msgs if wanted(m)]
    if missing and APART_LISTS.match(req.oncord_path):
        return later(lambda: fill_held(missing) or changed)
    return changed
