# SPDX-License-Identifier: GPL-3.0-or-later

import collections
import re
import threading
import time
import urllib.parse

import oncord_guilds
import open_channel
import paths
from files import write_atomic
from logs import log
from oncord_api import CDN, api, default_avatar, hooks, known_user, send_event

NAME = "WhoReacted"
DESCRIPTION = "Shows who reacted, and sends Discord requests for that while you scroll"
CATEGORY = "Chat"

SHOWN = 5  # avatars per reaction (the native side draws at most 5)
KEEP = 3000  # reactions and messages remembered, oldest dropped first
WORKERS = 2  # requests at a time
START_GAP = 0.25  # seconds between the starts of any two requests
MAX_QUEUE = 40  # reactions that may wait; past it the oldest are dropped (asked for when they're drawn again)
MANY = 8  # different reactions on a message; with more than this none are asked for
RETRY = 120.0  # seconds before a reaction is asked for again after a failure
CONTEXT = 50  # messages asked for around a message we have no copy of
REDRAWS = (0.05, 0.6, 1.6)
MARKS = (1 << 26, 1 << 27)
POLL = 0.1  # seconds between looks at the requests file
OFF_POLL = 1.0  # seconds between looks at whether the plugin is on again
FILE = paths.config_dir() / "native-reactors.txt"
REQUESTS_NAME = "native-reactor-requests.txt"  # next to FILE

MESSAGES = re.compile(r"^/channels/(\d+)/messages$")

lock = threading.RLock()
cv = threading.Condition(lock)
users = collections.OrderedDict()  # (message id, emoji key) -> [(avatar url, name, user id), ...]
counts = {}  # (message id, emoji key) -> how many reacted, as last seen in a list
kinds = {}  # (message id, emoji key) -> which to ask for: 0 reactions, 1 super reactions
variety = collections.OrderedDict()  # message id -> the keys of its reactions
not_before = {}  # (message id, emoji key) -> when it may be asked for (monotonic; inf: it was)
emojis = collections.OrderedDict()  # (message id, emoji key) -> the emoji, as Discord sends it
messages = collections.OrderedDict()
channel_of = collections.OrderedDict()  # message id -> channel id
guild_of = {}
visible = collections.deque()  # jobs: reactions on screen (and messages around them)
queued = set()  # (message id, emoji key) of each reaction job; ("ctx", message id)
waiting = {}  # message id -> reactions on screen waiting for its context
asking = {}  # channel id ("": not known) -> the message its context is asked around
around = collections.OrderedDict()  # message id -> when its context may be asked for again (inf: it was)
pace = {"next": 0.0, "paused": 0.0}
native = {"stamp": None, "started": time.time()}
redrawing = set()
marked = {}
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


def person(user):
    return avatar_url(user), clean(user.get("global_name") or user.get("username")), str(user["id"])


def clean(text):
    return re.sub(r"[\t\r\n]+", " ", text or "").strip() or "?"


def _cap(d, n=None):
    n = KEEP if n is None else n
    while len(d) > n:
        d.popitem(last=False)


def idle():
    """Nothing waiting or being fetched (for tests)."""
    with lock:
        return not (visible or queued)


def enqueue(cid, mid, emoji):
    k = (str(mid), key_of(emoji))
    with lock:
        if k in queued:
            return
        queued.add(k)
        visible.append(("r", str(cid), str(mid), emoji))
        jobs = [j for j in visible if j[0] == "r"]
        for old in jobs[: max(0, len(jobs) - MAX_QUEUE)]:
            visible.remove(old)
            queued.discard((old[2], key_of(old[3])))
        cv.notify()


def want(mid, key, cid="0"):
    """A reaction on screen with nobody yet (from the native side)."""
    mid, key = str(mid), str(key)
    k = (mid, key)
    with lock:
        if cid and cid != "0":
            channel_of[mid] = cid
            _cap(channel_of)
        if k in users or time.monotonic() < not_before.get(k, 0) or len(variety.get(mid, ())) > MANY:
            return
        emoji = emojis.get(k) or (None if key.isdigit() else {"id": None, "name": key})
        cid = channel_of.get(mid)
        if mid in messages and emoji and cid:
            enqueue(cid, mid, emoji)
        elif (cid or "") in asking:  # the messages around another one on screen are coming
            waiting[asking[cid or ""]].add(k)
        elif time.monotonic() < around.get(mid, 0):
            if emoji and cid:
                enqueue(cid, mid, emoji)
        else:
            asking[cid or ""] = mid
            waiting[mid] = {k}
            queued.add(("ctx", mid))
            visible.appendleft(("c", mid))
            cv.notify()


def _wait_turn():
    """Block until a request may start (START_GAP apart, after a 429's wait)."""
    while True:
        with lock:
            now = time.monotonic()
            at = max(pace["next"], pace["paused"])
            if at <= now:
                pace["next"] = now + START_GAP
                return
        time.sleep(min(at - now, 1.0))


def call(path):
    """GET path, paced. A 429 holds every request here for as long as Discord
    says, and is retried once."""
    for attempt in (0, 1):
        _wait_turn()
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


def fetch(job):
    """[(avatar url, name, user id), ...], or None if Discord didn't say."""
    _, cid, mid, emoji = job
    name = f"{emoji['name']}:{emoji['id']}" if emoji.get("id") else emoji.get("name") or ""
    path = f"/channels/{cid}/messages/{mid}/reactions/{urllib.parse.quote(name, safe='')}"
    found, seen = [], set()
    for kind in kinds.get((mid, key_of(emoji)), (0,)):
        if len(found) >= SHOWN:
            break
        status, data = call(f"{path}?limit={SHOWN}&type={kind}")
        if status in (403, 404):
            return []  # not for you, or the reaction is gone
        if status != 200 or not isinstance(data, list):
            return None
        for u in data:
            if isinstance(u, dict) and u.get("id") and u["id"] not in seen:
                seen.add(u["id"])
                found.append(person(u))
    return found[:SHOWN]


def context(mid):
    with lock:
        c = channel_of.get(mid) or open_channel.current()
    status, data = call(f"/channels/{c}/messages?around={mid}&limit={CONTEXT}") if c else (404, None)
    answered = 200 <= status < 500 and status != 429
    with lock:
        around[mid] = float("inf") if answered else time.monotonic() + RETRY
        _cap(around)
    if status == 200 and isinstance(data, list):
        home = oncord_guilds.channel(c) or {}
        if not home.get("guild_id") and home.get("type") is None and c not in guild_of:
            s2, ch = call(f"/channels/{c}")
            if s2 == 200 and isinstance(ch, dict):
                guild_of[c] = ch.get("guild_id")
        for msg in data:
            if isinstance(msg, dict) and msg.get("id"):
                msg.setdefault("channel_id", c)
                remember(msg)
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
            out.append(f"{mid}\t{key}\t" + "\t".join(f"{url}\t{name}" for url, name, _uid in us))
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
        _cap(messages)


def next_mark(mid, more):
    left, last = marked.pop(mid, (0, 0))
    left += more
    if left <= 0:
        return 0
    mark = MARKS[last == MARKS[0]]
    marked[mid] = (left, mark)
    return mark


def redraw(mid, again=True):
    with lock:
        if again:
            redrawing.discard(mid)
        msg = messages.get(mid)
        if not msg:
            marked.pop(mid, None)
            return
        msg = dict(msg, flags=(msg.get("flags") or 0) | next_mark(mid, len(REDRAWS) - 1 if again else -1))
    cid = str(msg.get("channel_id"))
    g = (oncord_guilds.channel(cid) or {}).get("guild_id") or guild_of.get(cid)
    if g and not msg.get("guild_id"):  # Phoenix ignores a server message's update without it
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


def _cap_plain(d):
    while len(d) > KEEP * 2:
        del d[next(iter(d))]


def store(mid, emoji, found):
    changed = False
    with lock:
        for k in keys_of(emoji):
            old = users.pop((mid, k), None)
            if found:
                users[(mid, k)] = found
            changed |= old != (found or None)
        _cap(users)
        try:
            write()
        except OSError:
            pass
    if changed:
        schedule_redraw(mid)


def ask_again_after(mid, emoji, seconds):
    """seconds: 0 when its count changed, inf when Discord has answered."""
    with lock:
        for k in keys_of(emoji):
            not_before.pop((mid, k), None)
            if seconds:
                not_before[(mid, k)] = time.monotonic() + seconds
        _cap_plain(not_before)


def log_failure(doing):
    """Log the error being handled, but only the first one: the threads go on, and it could come back many times a
    second."""
    if doing not in logged:
        logged.add(doing)
        log.exception("WhoReacted: %s failed", doing)


def take():
    with lock:
        while not visible:
            cv.wait()
        return visible.popleft()


def worker():
    while True:
        job = take()
        try:
            if job[0] == "c":
                context(job[1])
                continue
            _, _cid, mid, emoji = job
            ask_again_after(mid, emoji, float("inf"))  # now: a change while it's asked for counts
            found = fetch(job)
            if found is None:
                ask_again_after(mid, emoji, RETRY)
            else:
                store(mid, emoji, found)
            with lock:
                queued.discard((mid, key_of(emoji)))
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
                    ask_again_after(job[2], job[3], RETRY)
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
    rows = []
    for line in text.split("\n"):
        f = line.split("\t")
        if len(f) == 4 and f[3] == "." and f[0].isdigit() and f[1] and f[2].isdigit():
            rows.append(f)  # (a line cut short while being written has no ".")
    for mid, key, cid, _ in reversed(rows):  # the newest drawn first
        want(mid, key, cid)


def watcher():
    while True:
        on = hooks["plugin_enabled"](NAME)
        try:
            if on:
                read_requests()
        except Exception:
            log_failure("reading the requests")
        time.sleep(POLL if on else OFF_POLL)


for _i in range(WORKERS):
    threading.Thread(target=worker, daemon=True, name=f"oncord-whoreacted-{_i}").start()
threading.Thread(target=watcher, daemon=True, name="oncord-whoreacted-requests").start()


def remember(msg):
    """Keep a message from a list, and what it says about its reactions."""
    if not isinstance(msg, dict) or not msg.get("id") or not msg.get("channel_id"):
        return
    keep(msg)
    mid, keys = str(msg["id"]), set()
    with lock:
        for r in msg.get("reactions") or []:
            if not isinstance(r, dict) or not isinstance(r.get("emoji"), dict):
                continue
            k = (mid, key_of(r["emoji"]))
            keys.add(k[1])
            if k in counts and counts[k] != r.get("count"):
                ask_again_after(mid, r["emoji"], 0)
            counts.pop(k, None)
            counts[k] = r.get("count")
            how = r.get("count_details") or {}
            kinds.pop(k, None)
            if how.get("burst"):
                kinds[k] = (0, 1) if how.get("normal") else (1,)
        variety.pop(mid, None)
        variety[mid] = keys
        _cap(variety)
        _cap_plain(counts)
        _cap_plain(kinds)


def reacted(data, added):
    """Somebody reacted or took it back, on screen or not. Nothing is asked for: the event says who."""
    mid, emoji, uid = str(data.get("message_id")), data["emoji"], str(data.get("user_id"))
    k = (mid, key_of(emoji))
    ask_again_after(mid, emoji, 0)  # if nobody is known for it and it's on screen
    with lock:
        if added and mid in variety:
            variety[mid].add(k[1])
        if added and (data.get("burst") or data.get("type") == 1) and 1 not in kinds.get(k, ()):
            kinds[k] = (*kinds.get(k, (0,)), 1)
        have = users.get(k)
    if not have:
        return
    left = [u for u in have if u[2] != uid]
    if added and len(left) < SHOWN:
        user = (data.get("member") or {}).get("user") or known_user(uid)
        if not user or not user.get("id"):
            return
        left.append(person(user))
    if added and len(have) == len(left):
        return  # there already
    store(mid, emoji, left)


def on_response(req, data):
    if req.method == "GET" and MESSAGES.match(req.oncord_path) and isinstance(data, list):
        for msg in data:  # newest first: what's on screen goes first
            remember(msg)
    return False


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event in ("MESSAGE_CREATE", "MESSAGE_UPDATE"):
        keep(data)
    elif event == "MESSAGE_DELETE":
        with lock:
            messages.pop(str(data.get("id")), None)
    elif event in ("MESSAGE_REACTION_ADD", "MESSAGE_REACTION_REMOVE") and isinstance(data.get("emoji"), dict):
        reacted(data, event == "MESSAGE_REACTION_ADD")
    elif event == "MESSAGE_REACTION_REMOVE_ALL":
        mid = str(data.get("message_id"))
        with lock:
            variety.pop(mid, None)
            for k in [k for k in users if k[0] == mid]:
                del users[k]
            try:
                write()
            except OSError:
                pass
    elif event == "MESSAGE_REACTION_REMOVE_EMOJI" and isinstance(data.get("emoji"), dict):
        mid = str(data.get("message_id"))
        with lock:
            variety.get(mid, set()).discard(key_of(data["emoji"]))
        store(mid, data["emoji"], [])
    return False
