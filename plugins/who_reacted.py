import collections
import os
import re
import threading
import time
import urllib.parse
from pathlib import Path

from oncord_api import api, send_event

NAME = "WhoReacted"
DESCRIPTION = "Renders the avatars of users who reacted to a message"
ENABLED_BY_DEFAULT = False

SHOWN = 5          # avatars per reaction (the native side draws at most 5)
KEEP = 3000
GAP = 0.35
IMAGES = 2.0
FILE = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "oncord" / "native-reactors.txt"

MESSAGES = re.compile(r"^/channels/(\d+)/messages$")

users = collections.OrderedDict()
counts = {}
jobs = collections.deque()
queued = set()
messages = collections.OrderedDict()
guild_of = {}                          # channel id -> server id (a message list doesn't say)
lock = threading.Lock()
wake = threading.Event()


def key_of(emoji):
    return str(emoji["id"]) if emoji.get("id") else emoji.get("name") or ""


def keys_of(emoji):
    out = [key_of(emoji)]
    if emoji.get("id") and emoji.get("name"):
        out.append(emoji["name"])
    return out


def avatar_url(user):
    uid = str(user.get("id") or 0)
    if user.get("avatar"):
        return f"https://cdn.discordapp.com/avatars/{uid}/{user['avatar']}.webp?size=80&quality=lossless"
    disc = user.get("discriminator")
    n = int(disc) % 5 if disc and disc != "0" else (int(uid) >> 22) % 6
    return f"https://cdn.discordapp.com/embed/avatars/{n}.png"


def clean(text):
    return re.sub(r"[\t\r\n]+", " ", text or "").strip() or "?"


def enqueue(cid, mid, emoji, burst=False, front=False, count=None):
    k = (str(mid), key_of(emoji))
    if not k[1]:
        return
    with lock:
        if count is not None and counts.get(k) == count:
            return
        if k in queued:
            return
        queued.add(k)
        job = (str(cid), str(mid), emoji, burst)
        jobs.appendleft(job) if front else jobs.append(job)
    wake.set()


def fetch(job):
    cid, mid, emoji, burst = job
    name = f"{emoji['name']}:{emoji['id']}" if emoji.get("id") else emoji.get("name") or ""
    path = f"/channels/{cid}/messages/{mid}/reactions/{urllib.parse.quote(name, safe='')}"
    found, seen = [], set()
    for kind in ((0, 1) if burst else (0,)):
        while True:
            status, data = api("GET", f"{path}?limit={SHOWN}&type={kind}")
            if status == 429 and isinstance(data, dict):
                time.sleep(float(data.get("retry_after") or 1) + 0.1)
                continue
            break
        if status == 404:
            return []
        if status != 200 or not isinstance(data, list):
            return None
        for u in data:
            if isinstance(u, dict) and u.get("id") and u["id"] not in seen:
                seen.add(u["id"])
                found.append((avatar_url(u), clean(u.get("global_name") or u.get("username"))))
        time.sleep(GAP)
    return found[:SHOWN]


def lines():
    out = []
    for (mid, key), us in users.items():
        if us:
            out.append(f"{mid}\t{key}\t" + "\t".join(f"{url}\t{name}" for url, name in us))
    return out


def write():
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text("".join(l + "\n" for l in lines()), encoding="utf-8", newline="\n")
    tmp.replace(FILE)


def keep(msg):
    if not isinstance(msg, dict) or not msg.get("id"):
        return
    mid = str(msg["id"])
    with lock:
        old = messages.pop(mid, None)
        if old is None and not msg.get("channel_id"):
            return   # a partial update of one we never saw
        messages[mid] = dict(old or {}, **{k: v for k, v in msg.items() if k != "reactions"})
        g = guild_of.get(str(messages[mid].get("channel_id")))
        if g and not messages[mid].get("guild_id"):
            messages[mid]["guild_id"] = g    # Phoenix ignores a server message's update without it
        while len(messages) > KEEP:
            messages.popitem(last=False)


def redraw(mid, again=True):
    with lock:
        msg = messages.get(mid)
        msg = dict(msg) if msg else None
    if msg:
        send_event("MESSAGE_UPDATE", msg)
        if again:
            t = threading.Timer(IMAGES, redraw, (mid, False))
            t.daemon = True
            t.start()


def store(job, found):
    _, mid, emoji, _ = job
    changed = False
    with lock:
        for k in keys_of(emoji):
            old = users.pop((mid, k), None)
            if found:
                users[(mid, k)] = found
            changed |= old != (found or None)
        while len(users) > KEEP:
            users.popitem(last=False)
        try:
            write()
        except OSError:
            pass
    if changed:
        redraw(mid)


def worker():
    while True:
        wake.wait()
        with lock:
            job = jobs.popleft() if jobs else None
            if job is None:
                wake.clear()
                continue
        found = fetch(job)
        with lock:
            queued.discard((job[1], key_of(job[2])))
            if found is None:
                counts.pop((job[1], key_of(job[2])), None)
        if found is not None:
            store(job, found)
        time.sleep(GAP)


threading.Thread(target=worker, daemon=True, name="oncord-whoreacted").start()


def remember(msg):
    if not isinstance(msg, dict) or not msg.get("id") or not msg.get("channel_id"):
        return
    keep(msg)
    for r in msg.get("reactions") or []:
        if isinstance(r, dict) and isinstance(r.get("emoji"), dict):
            burst = bool((r.get("count_details") or {}).get("burst"))
            enqueue(msg["channel_id"], msg["id"], r["emoji"], burst, count=r.get("count"))
            with lock:
                counts[(str(msg["id"]), key_of(r["emoji"]))] = r.get("count")


def note_guild(g):
    if isinstance(g, dict) and g.get("id"):
        for c in (g.get("channels") or []) + (g.get("threads") or []):
            if isinstance(c, dict) and c.get("id"):
                guild_of[str(c["id"])] = str(g["id"])


def on_response(req, data):
    if req.method == "GET" and MESSAGES.match(req.oncord_path) and isinstance(data, list):
        for msg in data:   # newest first: what's on screen goes first
            remember(msg)
    return False


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event == "READY":
        for g in data.get("guilds") or []:
            note_guild(g)
    elif event == "GUILD_CREATE":
        note_guild(data)
    elif event in ("CHANNEL_CREATE", "CHANNEL_UPDATE", "THREAD_CREATE", "THREAD_UPDATE") and data.get("guild_id"):
        guild_of[str(data.get("id"))] = str(data["guild_id"])
    elif event in ("MESSAGE_CREATE", "MESSAGE_UPDATE"):
        if data.get("guild_id") and data.get("channel_id"):
            guild_of[str(data["channel_id"])] = str(data["guild_id"])
        keep(data)
    elif event == "MESSAGE_DELETE":
        with lock:
            messages.pop(str(data.get("id")), None)
    elif event in ("MESSAGE_REACTION_ADD", "MESSAGE_REACTION_REMOVE") and isinstance(data.get("emoji"), dict):
        enqueue(data.get("channel_id"), data.get("message_id"), data["emoji"],
                bool(data.get("burst")) or data.get("type") == 1, front=True)
    elif event == "MESSAGE_REACTION_REMOVE_ALL":
        mid = str(data.get("message_id"))
        with lock:
            for k in [k for k in users if k[0] == mid]:
                del users[k]
            try:
                write()
            except OSError:
                pass
    elif event == "MESSAGE_REACTION_REMOVE_EMOJI" and isinstance(data.get("emoji"), dict):
        store((None, str(data.get("message_id")), data["emoji"], False), [])
    return False
