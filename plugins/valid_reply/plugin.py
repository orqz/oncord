# SPDX-License-Identifier: GPL-3.0-or-later
"""Fills in replies that would show "Message could not be loaded".

The original comes from the same page of history or the cache, else it is fetched while the answer or new message waits.
It can't be repaired afterwards: Phoenix ignores `referenced_message` in updates, and sending the message as new again
would notify twice. `referenced_message` null means deleted, so a reply that has the key, even null, is left alone.
"""

import json
import threading
import time

from oncord_api import (
    APART_LISTS,
    MESSAGE_LISTS,
    Lookups,
    Recent,
    api,
    hold,
    is_message,
    later,
    top_messages,
)

NAME = "ValidReply"
DESCRIPTION = "Fills in replies that Discord shows without their message"
CATEGORY = "Chat"
RESTART_NEEDED = False

REPLY = 19
PER_MINUTE = 10  # well under Discord's limits; oncord_api also caps all plugins together
KEEP = 100
WAIT = 1.0  # seconds a new message or a channel's history waits at most
WAIT_APART = 1.5  # pins and search results

cache = Recent(KEEP)  # message id -> message, or None (deleted)
asking = set()  # (channel id, original id): being fetched
quiet_until = 0.0  # Discord said to wait: no requests before this
lock = threading.Lock()
lookups = Lookups(lock, per_minute=PER_MINUTE)


def wanted(msg):
    """(channel id, message id) of the original a reply lacks, or None."""
    if msg.get("type") != REPLY:
        return None
    ref = msg.get("message_reference")
    if not isinstance(ref, dict) or not ref.get("message_id") or "referenced_message" in msg:
        return None
    cid = str(msg["channel_id"])
    return (cid, str(ref["message_id"])) if str(ref.get("channel_id") or cid) == cid else None


def plain(orig):
    out = json.loads(json.dumps(orig))
    out.pop("referenced_message", None)
    return out


def keep(mid, msg):
    with lock:
        cache[mid] = msg


def see(msg, page=None):
    """Fill the original in from the page or the cache. True if msg was changed."""
    want = wanted(msg)
    if not want:
        return False
    mid = want[1]
    orig = (page or {}).get(mid)
    if orig is None:
        with lock:
            if mid not in cache:
                return False
            orig = cache[mid]
    msg["referenced_message"] = None if orig is None else plain(orig)
    return True


def lookup(cid, mid):
    """The message, None (deleted / not shown) or "retry"."""
    global quiet_until
    if time.monotonic() < quiet_until:
        return "retry"
    status, data = api("GET", f"/channels/{cid}/messages?limit=1&around={mid}")
    if status == 200 and isinstance(data, list):
        return next((m for m in data if isinstance(m, dict) and str(m.get("id")) == mid), None)
    if status in (403, 404):
        return None
    if status == 429:
        quiet_until = time.monotonic() + min(float((data or {}).get("retry_after") or 1), 60)
    return "retry"


def resolve(key):
    try:
        got = lookup(*key)
        if got != "retry":
            keep(key[1], got)
    finally:
        with lock:
            asking.discard(key)


def known(key):
    """Found, or no longer being asked (hold() stops waiting for it)."""
    with lock:
        return key[1] in cache or key not in asking


def fill_held(msgs, seconds):
    """Fetch the originals, for `seconds` at most, and fill in what came. True if a message was changed."""
    keys = list(dict.fromkeys(k for k in map(wanted, msgs) if k))
    with lock:
        for key in keys:
            if key[1] not in cache and key not in asking:
                asking.add(key)
                lookups.add(key)
    hold(lookups, keys, resolve, known, seconds)
    with lock:  # over the limit or out of time: not asked at all, it couldn't be shown any more
        left = lookups.forget(keys)
        asking.difference_update(left)
    return any([see(m) for m in msgs])


def on_dispatch(event, data):
    if event != "MESSAGE_CREATE" or not is_message(data):
        return False
    if see(data):
        return True
    return later(lambda: fill_held([data], WAIT)) if wanted(data) else False


def on_response(req, data):
    if req.method != "GET" or not MESSAGE_LISTS.match(req.oncord_path):
        return False
    msgs = top_messages(data)
    page = {str(m["id"]): m for m in msgs}
    changed = any([see(m, page) for m in msgs])
    missing = [m for m in msgs if wanted(m)]
    if missing:
        seconds = WAIT_APART if APART_LISTS.match(req.oncord_path) else WAIT
        return later(lambda: fill_held(missing, seconds) or changed)
    return changed
