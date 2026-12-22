# SPDX-License-Identifier: GPL-3.0-or-later

import collections
import json
import re
import threading
import time

import oncord_guilds
from oncord_api import (
    APART_LISTS,
    MESSAGE_LISTS,
    Lookups,
    api,
    define_settings,
    hold,
    id_list,
    later,
    send_event,
    top_messages,
    walk,
)

NAME = "BlurNSFW"
DESCRIPTION = "Blurs pictures in age-restricted channels until you click them"
CATEGORY = "Privacy"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "ignoredChannels": {
            "type": "string",
            "label": "Ignored channels",
            "description": "Channel IDs where nothing is blurred, separated by commas",
            "default": "",
        },
    },
)

IS_SPOILER = 1 << 3
CHANNELS = re.compile(r"^/guilds/(\d+)/channels$|^/channels/(\d+)$")
THREADS = (10, 11, 12)
KEEP = 300
RETRY = 60  # seconds until a channel is asked for again after a failure

nsfw = {}  # channel id -> True / False
parent = {}  # thread id -> parent channel id
asked = set()
failed = {}
dms = set()  # DMs and group DMs: never NSFW, never asked for
waiting = collections.defaultdict(list)
lock = threading.Lock()
lookups = Lookups(lock)
_worker = []


def note(c):
    if not isinstance(c, dict) or "id" not in c or "type" not in c:
        return False
    cid = str(c["id"])
    if c.get("type") in (1, 3):
        dms.add(cid)
    if c.get("type") in THREADS and c.get("parent_id"):
        parent[cid] = str(c["parent_id"])
    if "nsfw" in c:
        nsfw[cid] = bool(c["nsfw"])
    return False


def is_nsfw(cid):
    p = parent.get(cid)
    if cid in nsfw and (nsfw[cid] or not p):
        return nsfw[cid]
    if p and p in nsfw:
        return nsfw[p]
    return nsfw.get(cid)


def blurred(cid):
    state = is_nsfw(cid)
    if state is None:
        state = cid not in dms and failed.get(cid, 0) > time.monotonic()
    return state and not ignored(cid)


def ignored(cid):
    ids = id_list(SETTINGS.store.ignoredChannels)
    return cid in ids or parent.get(cid) in ids


def spoil(msg):
    changed = False
    for a in msg.get("attachments") or []:
        if not isinstance(a, dict):
            continue
        if not (a.get("flags") or 0) & IS_SPOILER:
            a["flags"] = (a.get("flags") or 0) | IS_SPOILER
            changed = True
        if a.get("filename") and not str(a["filename"]).startswith("SPOILER_"):
            a["filename"] = "SPOILER_" + a["filename"]
            changed = True
    return changed


def ask_later(cid, msg):
    with lock:
        if len(waiting[cid]) < KEEP:
            out = json.loads(json.dumps(msg))
            out.pop("reactions", None)
            waiting[cid].append(out)
        if cid in asked:
            return
        asked.add(cid)
        lookups.add(cid)
        if not _worker:
            _worker.append(threading.Thread(target=worker, daemon=True, name="oncord-blurnsfw"))
            _worker[0].start()


def worker():
    while True:
        resolve(lookups.next())
        time.sleep(0.3)


def resolve(cid):
    status, ch = api("GET", f"/channels/{cid}")
    if status == 200 and isinstance(ch, dict):
        note(ch)
        if ch.get("parent_id") and ch.get("type") in THREADS and str(ch["parent_id"]) not in nsfw:
            s2, p = api("GET", f"/channels/{ch['parent_id']}")
            if s2 == 200:
                note(p)
        if ch.get("type") not in THREADS:
            nsfw.setdefault(cid, False)  # Discord answered and says nothing about it
    with lock:
        if is_nsfw(cid) is None:
            failed[cid] = time.monotonic() + RETRY
            asked.discard(cid)
        msgs = waiting.pop(cid, [])
    seen = ch if status == 200 and isinstance(ch, dict) else oncord_guilds.channel(cid) or {}
    gid = seen.get("guild_id")
    if blurred(cid):
        for m in msgs:
            if gid:
                m.setdefault("guild_id", gid)  # Phoenix ignores a server message's update without it
            if spoil(m):
                send_event("MESSAGE_UPDATE", m)


def known(cid):
    with lock:
        return is_nsfw(cid) is not None or cid not in waiting


def spoil_held(msgs, hint):
    hold(lookups, [str(m["channel_id"]) for m in msgs], resolve, known)
    changed = False
    for m in msgs:
        cid = str(m["channel_id"])
        if blurred(cid) or (is_nsfw(cid) is None and cid in waiting and not ignored(cid)):
            changed |= spoil(m)
    return changed


def handle(msg, guild_hint=None):
    if not isinstance(msg, dict) or not msg.get("attachments") or not msg.get("channel_id"):
        return False
    cid = str(msg["channel_id"])
    if blurred(cid):
        return spoil(msg)
    if is_nsfw(cid) is None and (msg.get("guild_id") or guild_hint):
        ask_later(cid, msg)
    return False


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event in ("READY", "GUILD_CREATE"):
        walk(data, note)
    elif event in ("CHANNEL_CREATE", "CHANNEL_UPDATE", "THREAD_CREATE", "THREAD_UPDATE"):
        note(data)
    elif event in ("MESSAGE_CREATE", "MESSAGE_UPDATE"):
        return handle(data)
    return False


def on_response(req, data):
    if req.method != "GET":
        return False
    path = req.oncord_path
    if CHANNELS.match(path):
        walk(data, note)
        return False
    m = MESSAGE_LISTS.match(path)
    if not m:
        return False
    hint = m.group(1) is None or m.group(1) not in dms
    msgs = top_messages(data, is_message)
    changed = False
    for msg in msgs:
        changed |= handle(msg, guild_hint=hint)
    pending = [msg for msg in msgs if msg.get("attachments") and is_nsfw(str(msg["channel_id"])) is None]
    if pending and APART_LISTS.match(path):
        return later(lambda: spoil_held(pending, hint) or changed)
    return changed


def is_message(d):
    return "channel_id" in d and "id" in d and "content" in d
