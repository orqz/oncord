# SPDX-License-Identifier: GPL-3.0-or-later

import collections
import re
import threading
import time
import urllib.parse

import paths
from files import write_atomic
from logs import log
from oncord_api import CDN, api, default_avatar, send_event

NAME = "WhoReacted"
DESCRIPTION = "Shows who reacted, and sends Discord requests for that while you scroll"
CATEGORY = "Chat"

SHOWN = 5  # avatars per reaction (the native side draws at most 5)
KEEP = 3000  # reactions and messages remembered, oldest dropped first
WORKERS = 2  # requests at a time
START_GAP = 0.25  # seconds between the starts of any two requests
BG_GAP = 1.5
MAX_QUEUE = 40
FRESH = 120.0
CONTEXT = 50  # messages asked for around a message we have no copy of
REDRAWS = (0.05, 0.6, 1.6)
NATIVE_ON = 600.0
POLL = 0.1  # seconds between looks at the requests file
FILE = paths.config_dir() / "native-reactors.txt"
REQUESTS_NAME = "native-reactor-requests.txt"  # next to FILE

MESSAGES = re.compile(r"^/channels/(\d+)/messages$")
VIEWED = re.compile(r"^/channels/(\d+)/(?:messages(?:/\d+/ack)?|typing)$")

lock = threading.RLock()
cv = threading.Condition(lock)
users = collections.OrderedDict()
counts = {}
fetched = {}
emojis = collections.OrderedDict()  # (message id, emoji key) -> the emoji, as Discord sends it
messages = collections.OrderedDict()
channel_of = collections.OrderedDict()  # message id -> channel id
guild_of = {}
recent = collections.OrderedDict()
visible = collections.deque()  # jobs: reactions on screen (and messages around them)
urgent = collections.deque()
background = collections.deque()
queued = set()  # (message id, emoji key) of each reaction job; ("ctx", message id)
waiting = {}  # message id -> reactions on screen waiting for its context
asking = {}  # channel id ("": not known) -> the message its context is asked around
context_at = {}
pace = {"next": 0.0, "paused": 0.0, "bg": -1e9}
native = {"seen": -1e9, "stamp": None, "started": time.time()}
redrawing = set()
logged = set()  # what failed before and is in the log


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
        return f"{CDN}/avatars/{uid}/{user['avatar']}.webp?size=80&quality=lossless"
    return default_avatar(uid, user.get("discriminator"))


def clean(text):
    return re.sub(r"[\t\r\n]+", " ", text or "").strip() or "?"


def _cap(d, n=None):
    n = KEEP if n is None else n
    while len(d) > n:
        d.popitem(last=False)


def native_on():
    return time.monotonic() - native["seen"] < NATIVE_ON


def idle():
    """Nothing waiting or being fetched (for tests)."""
    with lock:
        return not (visible or urgent or background or queued)


def enqueue(cid, mid, emoji, burst=False, count=None, where=background):
    k = (str(mid), key_of(emoji))
    if not k[1] or not cid:
        return
    with lock:
        if count is not None and counts.get(k) == count:
            return
        emojis[k] = emoji
        _cap(emojis)
        if k in queued:
            lower = (background,) if where is urgent else (background, urgent) if where is visible else ()
            for other in lower:
                for j in list(other):
                    if j[0] == "r" and (j[2], key_of(j[3])) == k:
                        other.remove(j)
                        where.append(j)
                        cv.notify()
            return
        queued.add(k)
        where.append(("r", str(cid), str(mid), emoji, burst))
        while len(background) > MAX_QUEUE:
            old = background.popleft()
            queued.discard((old[2], key_of(old[3])))
        cv.notify()


def want(mid, key, cid="0"):
    """A reaction on screen with nobody yet (from the native side)."""
    mid, key = str(mid), str(key)
    k = (mid, key)
    now = time.monotonic()
    with lock:
        if cid and cid != "0":
            channel_of[mid] = cid
            _cap(channel_of)
        if k in users or now - fetched.get(k, -1e9) < FRESH:
            return
        emoji = emojis.get(k) or (None if key.isdigit() else {"id": None, "name": key})
        cid = channel_of.get(mid)
        if mid in messages and emoji and cid:
            enqueue(cid, mid, emoji, where=visible)
        elif (cid or "") in asking:  # the messages around another one on screen are coming
            waiting[asking[cid or ""]].add(k)
        elif now - context_at.get(mid, -1e9) < FRESH:
            if emoji and cid:
                enqueue(cid, mid, emoji, where=visible)
        else:
            asking[cid or ""] = mid
            waiting[mid] = {k}
            queued.add(("ctx", mid))
            visible.appendleft(("c", mid))
            cv.notify()


def _wait_turn(bg=False):
    """Block until a request may start (START_GAP apart, after a 429's wait)."""
    while True:
        with lock:
            now = time.monotonic()
            at = max(pace["next"], pace["paused"], pace["bg"] + BG_GAP if bg else 0)
            if at <= now:
                pace["next"] = now + START_GAP
                if bg:
                    pace["bg"] = now
                return
        time.sleep(min(at - now, 1.0))


def call(path, bg=False):
    """GET path, paced. A 429 holds every request here for as long as Discord
    says, and is retried once."""
    for attempt in (0, 1):
        _wait_turn(bg)
        status, data = api("GET", path)
        if status != 429 or attempt:
            break
        wait = 1.0
        if isinstance(data, dict):
            try:
                wait = float(data.get("retry_after") or 1)
            except (TypeError, ValueError):
                pass
        with lock:
            pace["paused"] = max(pace["paused"], time.monotonic() + min(wait, 30) + 0.1)
    return status, data


def fetch(job, bg=False):
    _, cid, mid, emoji, burst = job
    name = f"{emoji['name']}:{emoji['id']}" if emoji.get("id") else emoji.get("name") or ""
    path = f"/channels/{cid}/messages/{mid}/reactions/{urllib.parse.quote(name, safe='')}"
    found, seen = [], set()
    for kind in (0, 1) if burst else (0,):
        status, data = call(f"{path}?limit={SHOWN}&type={kind}", bg)
        if status == 404:
            return []
        if status != 200 or not isinstance(data, list):
            return None
        for u in data:
            if isinstance(u, dict) and u.get("id") and u["id"] not in seen:
                seen.add(u["id"])
                found.append((avatar_url(u), clean(u.get("global_name") or u.get("username"))))
    return found[:SHOWN]


def context(mid):
    with lock:
        context_at[mid] = time.monotonic()
        _cap_times(context_at)
        cid = channel_of.get(mid)
        tries = [cid] if cid else list(reversed(recent))[:2]
    for c in tries:
        status, data = call(f"/channels/{c}/messages?around={mid}&limit={CONTEXT}")
        if status != 200 or not isinstance(data, list):
            continue
        if c not in guild_of:
            s2, ch = call(f"/channels/{c}")
            if s2 == 200 and isinstance(ch, dict):
                guild_of[c] = str(ch.get("guild_id") or "")
        hit = False
        for msg in data:
            if isinstance(msg, dict) and msg.get("id"):
                msg.setdefault("channel_id", c)
                remember(msg, fetch_them=False)
                hit |= str(msg["id"]) == mid
        if hit:
            break
    with lock:
        queued.discard(("ctx", mid))
        for c, m in list(asking.items()):
            if m == mid:
                del asking[c]
        keys = waiting.pop(mid, set())
    for m, key in sorted(keys, reverse=True):  # the reactions on screen that waited for it, newest first
        want(m, key)


def lines():
    out = []
    for (mid, key), us in users.items():
        if us:
            out.append(f"{mid}\t{key}\t" + "\t".join(f"{url}\t{name}" for url, name in us))
    return out


def write():
    write_atomic(FILE, "".join(ln + "\n" for ln in lines()))


def keep(msg):
    if not isinstance(msg, dict) or not msg.get("id"):
        return
    mid = str(msg["id"])
    with lock:
        old = messages.pop(mid, None)
        if old is None and not msg.get("channel_id"):
            return  # a partial update of one we never saw
        messages[mid] = dict(old or {}, **{k: v for k, v in msg.items() if k != "reactions"})
        cid = str(messages[mid].get("channel_id"))
        channel_of.pop(mid, None)
        channel_of[mid] = cid
        _cap(channel_of)
        for r in msg.get("reactions") or []:
            if isinstance(r, dict) and isinstance(r.get("emoji"), dict) and key_of(r["emoji"]):
                emojis[(mid, key_of(r["emoji"]))] = r["emoji"]
        _cap(emojis)
        g = guild_of.get(cid)
        if g and not messages[mid].get("guild_id"):
            messages[mid]["guild_id"] = g  # Phoenix ignores a server message's update without it
        _cap(messages)


def redraw(mid, again=True):
    with lock:
        if again:
            redrawing.discard(mid)
        msg = messages.get(mid)
        msg = dict(msg) if msg else None
    if not msg:
        return
    g = guild_of.get(str(msg.get("channel_id")))
    if g and not msg.get("guild_id"):
        msg["guild_id"] = g
    send_event("MESSAGE_UPDATE", msg)
    if again:
        for delay in REDRAWS[1:]:
            t = threading.Timer(max(delay - REDRAWS[0], 0), redraw, (mid, False))
            t.daemon = True
            t.start()


def schedule_redraw(mid):
    with lock:
        if mid in redrawing:
            return
        redrawing.add(mid)
    t = threading.Timer(REDRAWS[0], redraw, (mid,))
    t.daemon = True
    t.start()


def _cap_times(d):
    if len(d) > KEEP * 2:
        for k in sorted(d, key=d.get)[: len(d) - KEEP]:
            del d[k]


def store(job, found):
    mid, emoji = job[2], job[3]
    changed = False
    with lock:
        for k in keys_of(emoji):
            old = users.pop((mid, k), None)
            if found:
                users[(mid, k)] = found
            changed |= old != (found or None)
            fetched[(mid, k)] = time.monotonic()
        _cap(users)
        _cap_times(fetched)
        try:
            write()
        except OSError:
            pass
    if changed:
        schedule_redraw(mid)


def log_failure(doing):
    """Log the error being handled, but only the first one: the threads go on, and it could come back many times a
    second."""
    if doing not in logged:
        logged.add(doing)
        log.exception("WhoReacted: %s failed", doing)


def take():
    with lock:
        while True:
            for q in (visible, urgent):
                if q:
                    return q.popleft(), False
            if background:
                return background.popleft(), True
            cv.wait()


def worker():
    while True:
        job, bg = take()
        try:
            if job[0] == "c":
                context(job[1])
                continue
            found = fetch(job, bg)
            k = (job[2], key_of(job[3]))
            if found is not None:
                store(job, found)
            with lock:
                queued.discard(k)
                if found is None:
                    counts.pop(k, None)
        except Exception:
            log_failure("a lookup")
            with lock:
                if job[0] == "c":
                    queued.discard(("ctx", job[1]))
                    for c, m in list(asking.items()):
                        if m == job[1]:
                            del asking[c]
                    waiting.pop(job[1], None)
                else:
                    queued.discard((job[2], key_of(job[3])))


def read_requests():
    """native-reactor-requests.txt, when it changed: reactions on screen with nobody."""
    path = FILE.parent / REQUESTS_NAME
    try:
        st = path.stat()
    except OSError:
        return
    stamp = (st.st_mtime_ns, st.st_size)
    if stamp == native["stamp"]:
        return
    native["stamp"] = stamp
    if st.st_mtime < native["started"] - 5:
        return  # left from an earlier run
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    native["seen"] = time.monotonic()
    rows = []
    for line in text.split("\n"):
        f = line.split("\t")
        if len(f) == 4 and f[3] == "." and f[0].isdigit() and f[1] and f[2].isdigit():
            rows.append(f)  # (a line cut short while being written has no ".")
    for mid, key, cid, _ in reversed(rows):  # the newest drawn first
        want(mid, key, cid)


def watcher():
    while True:
        try:
            read_requests()
        except Exception:
            log_failure("reading the requests")
        time.sleep(POLL)


for _i in range(WORKERS):
    threading.Thread(target=worker, daemon=True, name=f"oncord-whoreacted-{_i}").start()
threading.Thread(target=watcher, daemon=True, name="oncord-whoreacted-requests").start()


def remember(msg, fetch_them=True):
    if not isinstance(msg, dict) or not msg.get("id") or not msg.get("channel_id"):
        return
    keep(msg)
    fetch_them = fetch_them and not native_on()
    for r in msg.get("reactions") or []:
        if isinstance(r, dict) and isinstance(r.get("emoji"), dict):
            k = (str(msg["id"]), key_of(r["emoji"]))
            with lock:
                if k in counts and counts[k] != r.get("count"):
                    fetched.pop(k, None)
            if fetch_them:
                burst = bool((r.get("count_details") or {}).get("burst"))
                enqueue(msg["channel_id"], msg["id"], r["emoji"], burst, count=r.get("count"))
            with lock:
                counts[k] = r.get("count")


def note_guild(g):
    if isinstance(g, dict) and g.get("id"):
        for c in (g.get("channels") or []) + (g.get("threads") or []):
            if isinstance(c, dict) and c.get("id"):
                guild_of[str(c["id"])] = str(g["id"])


def on_request(req):
    m = VIEWED.match(req.oncord_path)
    if m:
        with lock:
            recent.pop(m.group(1), None)
            recent[m.group(1)] = time.monotonic()
            _cap(recent, 4)
    return None


def on_response(req, data):
    if req.method == "GET" and MESSAGES.match(req.oncord_path) and isinstance(data, list):
        for msg in data:  # newest first: what's on screen goes first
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
        with lock:
            for k in keys_of(data["emoji"]):
                fetched.pop((str(data.get("message_id")), k), None)
        enqueue(
            data.get("channel_id"),
            data.get("message_id"),
            data["emoji"],
            bool(data.get("burst")) or data.get("type") == 1,
            where=urgent,
        )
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
        store(("r", None, str(data.get("message_id")), data["emoji"], False), [])
    return False
