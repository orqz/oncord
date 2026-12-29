# SPDX-License-Identifier: GPL-3.0-or-later
# The idea is from Vencord's BlurNSFW, GPL-3.0-or-later.
"""Blurs attachments in age-restricted channels until you click them: they are sent to Phoenix as spoilers. A channel
we don't know counts as NSFW until Discord has answered, and it's asked once you open the channel; its messages are sent
again then. Pins and search can't be updated, so they wait for the answer."""

import collections
import json
import re
import threading
import time

import oncord_api
import oncord_guilds
import open_channel
from files import write_atomic
from logs import log, what
from oncord_api import (
    APART_LISTS,
    MESSAGE_LISTS,
    Lookups,
    Recent,
    api,
    data_dir,
    define_settings,
    hold,
    id_list,
    later,
    send_event,
    theirs,
    top_messages,
    walk,
)

NAME = "BlurNSFW"
DESCRIPTION = "Blurs pictures others upload in age-restricted channels, not link previews"
CATEGORY = "Privacy"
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
FILES = ("attachments", "message_snapshots")
CHANNELS = re.compile(r"^/guilds/(\d+)/channels$|^/channels/(\d+)$")
THREADS = (10, 11, 12)
HISTORY = re.compile(r"^/channels/(\d+)/messages$")
KEEP = 300
KEEP_CHANNELS = 100  # that you haven't opened, with messages waiting
RETRY = 60  # seconds
FILE = data_dir() / "blur-nsfw.json"
KEEP_ANSWERS = 3000
KNOWN = 200_000  # channels
CHECK_AGAIN = 7 * 24 * 3600  # seconds
OPEN_MESSAGES = 50
SETTLE = 0.3  # seconds Phoenix gets to take a message in before it's sent a changed one

nsfw = Recent(KNOWN)
parent = Recent(KNOWN)  # thread id -> parent channel id
asked = set()  # being asked for now
failed = Recent(5000)  # channel id -> when it may be asked for again
dms = Recent(KNOWN)  # DMs and group DMs: never NSFW, never asked for
answers = {}  # channel id -> [nsfw or None, parent id or None, when Discord said so], also in FILE
waiting = collections.defaultdict(dict)  # channel id -> {message id: (message, its own FILES, blurred?, when)}
changed = Recent(500)  # message id -> (channel id, server id, its own FILES) of what Phoenix has blurred
shown = Recent(500)  # the same, of what show_all() took the blur from
lock = threading.RLock()
lookups = Lookups(lock)


def load():
    try:
        for cid, (state, above, when) in json.loads(FILE.read_text(encoding="utf-8")).items():
            answers[cid] = [state, above, float(when)]
            if state is not None:
                nsfw[cid] = bool(state)
            if above:
                parent[cid] = str(above)
    except FileNotFoundError:
        pass
    except (OSError, ValueError, TypeError, AttributeError) as e:
        log.warning("BlurNSFW: could not read %s: %s", FILE.name, what(e))


def keep(cid, when):
    with lock:
        answers.pop(cid, None)
        answers[cid] = [nsfw.get(cid), parent.get(cid), when]
        while len(answers) > KEEP_ANSWERS:
            del answers[next(iter(answers))]
        text = json.dumps(answers)
        try:
            write_atomic(FILE, text)
        except OSError as e:
            log.warning("BlurNSFW: could not write %s: %s", FILE.name, what(e))


load()


def note(c):
    if not isinstance(c, dict) or "id" not in c or "type" not in c:
        return False
    cid = str(c["id"])
    if c.get("type") in (1, 3):
        dms[cid] = True
    if c.get("type") in THREADS and c.get("parent_id"):
        parent[cid] = str(c["parent_id"])
    if "nsfw" in c:
        nsfw[cid] = bool(c["nsfw"])
        if cid in answers and answers[cid][0] != nsfw[cid]:
            keep(cid, time.time())
    return False


def is_dm(cid):
    return cid in dms or (oncord_guilds.channel(cid) or {}).get("type") in (1, 3)


def is_nsfw(cid):
    p = parent.get(cid)
    if cid in nsfw and (nsfw[cid] or not p):
        return nsfw[cid]
    if p and p in nsfw:
        return nsfw[p]
    return nsfw.get(cid)


def blurred(cid):
    return is_nsfw(cid) is not False and not ignored(cid)


def outdated(cid):
    known_since = [answers[c][2] for c in (cid, parent.get(cid)) if c in answers]
    return bool(known_since) and time.time() - min(known_since) > CHECK_AGAIN


def ignored(cid):
    ids = id_list(SETTINGS.store.ignoredChannels)
    return cid in ids or parent.get(cid) in ids


def files(msg):
    """Also those of what it forwards."""
    parts = [msg, *((s or {}).get("message") for s in msg.get("message_snapshots") or [])]
    return [a for p in parts if isinstance(p, dict) for a in p.get("attachments") or [] if isinstance(a, dict)]


def spoil(msg):
    changed = False
    for a in files(msg):
        if not (a.get("flags") or 0) & IS_SPOILER:
            a["flags"] = (a.get("flags") or 0) | IS_SPOILER
            changed = True
        if a.get("filename") and not str(a["filename"]).startswith("SPOILER_"):
            a["filename"] = f"SPOILER_{a['filename']}"
            changed = True
    return changed


def ask(cid, first=False):
    with lock:
        if cid in asked or failed.get(cid, 0) > time.monotonic():
            return
        asked.add(cid)
        lookups.add(cid, first)
        lookups.start(resolve, "oncord-blurnsfw")


def resolve(cid):
    status, ch = api("GET", f"/channels/{cid}")
    now = time.time()
    if status == 200 and isinstance(ch, dict):
        note(ch)
        above = str(ch["parent_id"]) if ch.get("parent_id") and ch.get("type") in THREADS else None
        if above and (above not in nsfw or outdated(above)):
            s2, p = api("GET", f"/channels/{above}")
            if s2 == 200 and isinstance(p, dict):
                note(p)
                nsfw.setdefault(above, False)
                keep(above, now)
        if ch.get("type") not in THREADS:
            nsfw.setdefault(cid, False)  # Discord answered and says nothing about it
        if is_nsfw(cid) is not None:
            keep(cid, now)
    else:
        ch = None
    with lock:
        asked.discard(cid)
        if ch is None or is_nsfw(cid) is None or outdated(cid):
            failed[cid] = time.monotonic() + RETRY
            return  # what waits stays blurred, until another try gets an answer
    show_again(cid, ch.get("guild_id") or (oncord_guilds.channel(cid) or {}).get("guild_id"))


def show_again(cid, gid):
    """The messages that are blurred and shouldn't be, or the other way round."""
    want = blurred(cid)
    with lock:
        found = list(waiting.get(cid, {}).items())
    for mid, (_msg, _own, is_blurred, when) in found:
        if is_blurred != want:
            time.sleep(max(0.0, when + SETTLE - time.monotonic()))
        with lock:  # it may have been edited or deleted meanwhile
            msg, own, is_blurred, _when = waiting.get(cid, {}).pop(mid, (None, {}, want, 0))
            if not waiting.get(cid):
                waiting.pop(cid, None)
        if is_blurred == want:
            continue
        m = dict(copied(msg), **own)
        m.pop("reactions", None)
        if gid:
            m.setdefault("guild_id", gid)  # Phoenix ignores a server message's update without it
        if want:
            keep_own(m, own)
            spoil(m)
        else:
            changed.pop(mid, None)
        send_event("MESSAGE_UPDATE", m)


def own_files(msg, before=()):
    """As they came, which spoil() changes. before: what an edit doesn't say anything about."""
    return copied({k: msg.get(k, dict(before).get(k)) for k in FILES if msg.get(k) or k not in msg and k in before})


def keep_own(msg, own):
    with lock:
        changed[str(msg["id"])] = (str(msg["channel_id"]), msg.get("guild_id"), copied(own))


def edited(update):
    """What it has now, so that switching off doesn't bring back the old pictures."""
    with lock:
        cid, gid, own = changed.get(str(update.get("id"))) or (None, None, None)
        if cid is None or not any(k in update for k in FILES):
            return
        own = own_files(update, own)
        if own:
            changed[str(update["id"])] = (cid, gid, own)
        else:
            del changed[str(update["id"])]


def show_all():
    """Switched off: the pictures as Discord sent them."""
    with lock:
        waiting.clear()  # all of them are in `changed` too
        found = list(changed.items())
        for mid, was in found:
            shown[mid] = was
        changed.clear()
    for mid, (cid, gid, own) in found:
        update = {"id": mid, "channel_id": cid, **own}
        if gid:
            update["guild_id"] = gid
        send_event("MESSAGE_UPDATE", update)


def blur_again():
    """Switched on: what show_all() showed, and what the open channel got while we were off."""
    with lock:
        found = [{"id": mid, "channel_id": cid, "guild_id": gid, **own} for mid, (cid, gid, own) in shown.items()]
        shown.clear()
    cid = open_channel.current()
    if cid and not is_dm(cid) and not ignored(cid) and (is_nsfw(cid) is None or outdated(cid)):
        resolve(cid)
    if cid and not is_dm(cid) and blurred(cid):
        status, msgs = api("GET", f"/channels/{cid}/messages?limit={OPEN_MESSAGES}")
        if status == 200:
            msgs = top_messages(msgs)
            newer = {str(m["id"]) for m in msgs}
            found = [m for m in found if m["id"] not in newer]
            gid = (oncord_guilds.channel(cid) or {}).get("guild_id")
            keys = ("id", "channel_id", *FILES)  # the rest may have been changed by other plugins
            found += [{k: m[k] for k in keys if k in m} | {"guild_id": gid} for m in msgs if pictures(m)]
    for msg in found:
        if not msg["guild_id"]:
            del msg["guild_id"]
        if oncord_api.hooks["plugin_enabled"](NAME) and handle(msg):
            send_event("MESSAGE_UPDATE", msg)


def copied(data):
    return json.loads(json.dumps(data))


def known(cid):
    """Can hold() stop waiting for this channel?"""
    with lock:
        return is_nsfw(cid) is not None or cid not in asked


def spoil_held(msgs):
    """For pins and search, which take no MESSAGE_UPDATE."""
    hold(lookups, [str(m["channel_id"]) for m in msgs], resolve, known)
    changed = False
    for m in msgs:
        if blurred(str(m["channel_id"])):
            changed |= spoil(m)
    return changed


def handle(msg):
    cid = str(msg["channel_id"])
    with lock:
        blur = blurred(cid)
        if (is_nsfw(cid) is None or outdated(cid)) and not ignored(cid):
            if cid not in waiting and len(waiting) >= KEEP_CHANNELS:
                waiting.pop(next((c for c in waiting if not open_channel.is_open(c)), None), None)
            if len(waiting[cid]) < KEEP or msg.get("id") in waiting[cid]:
                # the message itself, so that what plugins after this one change stays changed
                waiting[cid][msg.get("id")] = (msg, own_files(msg), blur, time.monotonic())
            if open_channel.is_open(cid):
                ask(cid)
        elif cid in waiting:
            waiting[cid].pop(msg.get("id"), None)
        if blur:
            keep_own(msg, own_files(msg))
        else:
            changed.pop(str(msg.get("id")), None)
    return spoil(msg) if blur else False


def follow(update):
    """An edit that handle() doesn't get: what waits must not undo it."""
    with lock:
        msgs = waiting.get(str(update.get("channel_id")), {})
        if update.get("id") not in msgs:
            return False
        msg, own, blur, when = msgs[update["id"]]
        own = own_files(update, own)
        if own:
            msgs[update["id"]] = (copied(msg) | copied(update), own, blur, when)
        else:
            del msgs[update["id"]]
    return blur and spoil(update)


def pictures(msg):
    """Not your own: an edit could save the new names."""
    return bool(files(msg) and msg.get("channel_id") and theirs(msg))


def on_switch(on):
    if on:  # channels may have changed while we weren't looking
        for answer in answers.values():
            answer[2] = 0
        threading.Thread(target=blur_again, daemon=True, name="oncord-blurnsfw-on").start()
    else:
        show_all()


def on_request(req):
    """Together with Phoenix, so the answer is there with the messages."""
    m = HISTORY.match(req.oncord_path) if req.method == "GET" else None
    if m and is_nsfw(m[1]) is None and not ignored(m[1]) and (oncord_guilds.channel(m[1]) or {}).get("guild_id"):
        ask(m[1], first=True)


EVENTS = (
    "READY",
    "GUILD_CREATE",
    "CHANNEL_CREATE",
    "CHANNEL_UPDATE",
    "THREAD_CREATE",
    "THREAD_UPDATE",
    "MESSAGE_CREATE",
    "MESSAGE_UPDATE",
    "MESSAGE_DELETE",
)


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event in ("READY", "GUILD_CREATE"):
        walk(data, note)
    elif event in ("CHANNEL_CREATE", "CHANNEL_UPDATE", "THREAD_CREATE", "THREAD_UPDATE"):
        note(data)
    elif event in ("MESSAGE_CREATE", "MESSAGE_UPDATE"):
        # without a server it's a DM, which is never NSFW
        if pictures(data) and (data.get("guild_id") or is_nsfw(str(data["channel_id"]))):
            return handle(data)
        if event == "MESSAGE_UPDATE":
            edited(data)
            return follow(data)
    elif event == "MESSAGE_DELETE":
        with lock:
            waiting.get(str(data.get("channel_id")), {}).pop(data.get("id"), None)
            changed.pop(str(data.get("id")), None)
    return False


def on_resend(event, data):
    """Other plugins send a message again, some as Discord has it."""
    cid = str(data.get("channel_id"))
    return pictures(data) and not is_dm(cid) and blurred(cid) and spoil(data)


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
    # history doesn't say whether the channel is in a server, so everything counts that isn't a known DM
    msgs = [msg for msg in top_messages(data) if pictures(msg) and not is_dm(str(msg["channel_id"]))]
    if not APART_LISTS.match(path):
        return any([handle(msg) for msg in msgs])
    changed, pending = False, []
    for msg in msgs:
        cid = str(msg["channel_id"])
        if is_nsfw(cid) is None and not ignored(cid):
            ask(cid)
            pending.append(msg)
        elif blurred(cid):
            changed |= spoil(msg)
    if pending:
        return later(lambda: spoil_held(pending) or changed)
    return changed
