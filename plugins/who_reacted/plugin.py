# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows the avatars of the first few people who reacted, inside each reaction.

    native-reactors.txt           "message id<TAB>emoji<TAB>avatar url<TAB>name<TAB>user id<TAB>avatar url..."
                                  and "<TAB>+41" when more people reacted than are in it
    native-reactor-requests.txt   "message id<TAB>emoji<TAB>channel id (0: not known)<TAB>."

The emoji is the emoji itself, or a custom emoji's id. The requests are reactions on screen that have nobody yet; each
is asked for once until its count changes. Messages from Phoenix's own cache never pass through here: the ones around
such a message are asked for once, which gives the names of custom emojis.
"""

import collections
import re
import sys
import threading
import time
import urllib.parse

import open_channel
import paths
from files import write_atomic
from logs import log
from oncord_api import CDN, api, default_avatar, define_settings, hooks, introduce, known_user, my_id

NAME = "WhoReacted"
DESCRIPTION = "Shows who reacted, and sends Discord requests for that while you scroll"
CATEGORY = "Chat"

SETTINGS = define_settings(
    NAME,
    {
        "clickableAvatars": {
            "type": "bool",
            "label": "Click for profiles",
            "description": "Opens someone's profile with a click on their avatar, and leaves the reaction alone",
            "default": True,
        },
        "reactionLimit": {
            "type": "number",
            "label": "Most reactions",
            "description": "Skips messages with more different reactions than this, from 1 to 10",
            "default": 8,
        },
        "reactorLimit": {
            "type": "number",
            "label": "Most people",
            "description": "Skips reactions that more people than this gave, or 0 to show all",
            "default": 0,
        },
        "disableReadOnlyChannels": {
            "type": "bool",
            "label": "Not where you can't write",
            "description": "Shows and asks nothing in channels without a message box for you, such as news",
            "default": False,
        },
    },
)

SHOWN = 5  # avatars per reaction (the native side draws at most 5)
MOST = 99  # the highest number after them, as in Discord
KEEP = 3000  # reactions and messages remembered, oldest dropped first
WORKERS = 2  # requests at a time
START_GAP = 0.25  # seconds between the starts of any two requests
MAX_QUEUE = 40  # reactions that may wait; past it the oldest are dropped (asked for when they're drawn again)
RETRY = 120.0  # seconds before a reaction is asked for again after a failure
CONTEXT = 50  # messages asked for around a message we have no copy of
POLL = 0.1  # seconds between looks at the requests file
OFF_POLL = 1.0  # seconds between looks at whether the plugin is on again
FILE = paths.config_dir() / "native-reactors.txt"
REQUESTS_NAME = "native-reactor-requests.txt"  # next to FILE

MESSAGES = re.compile(r"^/channels/(\d+)/messages$")

lock = threading.RLock()
cv = threading.Condition(lock)
users = collections.OrderedDict()  # (message id, emoji key) -> [(avatar url, name, user id, kinds), ...]
counts = {}  # (message id, emoji key) -> how many reacted: the last list's number, and the events since
nameless = {}  # (message id, emoji key) -> how many of those Discord doesn't name when it names everyone
latest = {}  # (message id, emoji key) -> {(user id, kind): added}, from the events since that list
kinds = {}  # (message id, emoji key) -> which to ask for: 0 reactions, 1 super reactions
variety = collections.OrderedDict()  # message id -> the keys of its reactions
not_before = {}  # (message id, emoji key) -> when it may be asked for (monotonic; inf: it was)
emojis = collections.OrderedDict()  # (message id, emoji key) -> the emoji, as Discord sends it
seen = collections.OrderedDict()  # ids of the messages that came past here
channel_of = collections.OrderedDict()  # message id -> channel id
visible = collections.deque()  # jobs: reactions on screen (and messages around them)
queued = set()  # (message id, emoji key) of each reaction job; ("ctx", message id)
waiting = {}  # message id -> reactions on screen waiting for its context
asking = {}  # channel id ("": not known) -> the message its context is asked around
around = collections.OrderedDict()  # message id -> when its context may be asked for again (inf: it was)
pace = {"next": 0.0, "paused": 0.0}
native = {"stamp": None, "started": time.time(), "rules": None}
told = collections.OrderedDict()  # ids of the people Phoenix was told about since it connected
logged = set()  # what failed before and is in the log


def key_of(emoji):
    return str(emoji["id"]) if emoji.get("id") else emoji.get("name") or ""


def avatar_url(user):
    uid = str(user.get("id") or 0)
    if user.get("avatar"):
        return f"{CDN}/avatars/{uid}/{user['avatar']}.webp?size=80&quality=lossless"
    return default_avatar(uid, user.get("discriminator"))


def person(user, *which):
    """which: 0 for a reaction, 1 for a super reaction. Someone can have both, and counts twice then."""
    return avatar_url(user), clean(user.get("global_name") or user.get("username")), str(user["id"]), which


def tell(people):
    """Phoenix opens a card without a name for someone it doesn't know, so it hears of everyone before their
    avatar shows."""
    with lock:
        new = [u for u in people if u.get("username") and u["id"] not in told and u["id"] != my_id()]
        if not new or not hooks["connected"]():
            return
        told.update(dict.fromkeys(u["id"] for u in new))
        _cap(told)
    introduce(new)


def rules():
    """What the settings leave out: (different reactions on a message, people on a reaction or 0, hidden people)."""
    other = sys.modules.get("oncord_plugin_no_blocked_messages")
    hidden = other.hidden_people() if other and hooks["plugin_enabled"](other.NAME) else ()
    s = SETTINGS.store
    return min(max(int(s.reactionLimit), 1), 10), max(int(s.reactorLimit), 0), frozenset(map(str, hidden))


def allowed(k, most, crowd):
    return len(variety.get(k[0], ())) <= most and not (crowd and (counts.get(k) or 0) > crowd)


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
    most, crowd, _hidden = rules()
    with lock:
        if cid and cid != "0":
            channel_of[mid] = cid
            _cap(channel_of)
        if k in users or time.monotonic() < not_before.get(k, 0) or not allowed(k, most, crowd):
            return
        emoji = emojis.get(k) or (None if key.isdigit() else {"id": None, "name": key})
        cid = channel_of.get(mid)
        if mid in seen and emoji and cid:
            enqueue(cid, mid, emoji)
        elif (cid or "") in asking:  # the messages around another one on screen are coming
            waiting[asking[cid or ""]].add(k)
        elif time.monotonic() < around.get(mid, 0):
            if emoji and cid:  # asked around it, and it wasn't there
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
    """GET path, paced. A 429 holds every request here for as long as Discord says, and is retried once."""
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
    """([(avatar url, name, user id, kinds), ...], whether that is everyone), or None if Discord didn't say."""
    _, cid, mid, emoji = job
    name = f"{emoji['name']}:{emoji['id']}" if emoji.get("id") else emoji.get("name") or ""
    path = f"/channels/{cid}/messages/{mid}/reactions/{urllib.parse.quote(name, safe='')}"
    found, everyone = {}, True
    for kind in kinds.get((mid, key_of(emoji)), (0,)):
        if len(found) >= SHOWN:
            everyone = False
            break
        status, data = call(f"{path}?limit={SHOWN}&type={kind}")
        if status in (403, 404):
            return [], False  # not for you, or the reaction is gone
        if status != 200 or not isinstance(data, list):
            return None
        everyone = everyone and len(data) < SHOWN
        data = [u for u in data if isinstance(u, dict) and u.get("id")]
        tell(data)
        for u in data:
            which = found[u["id"]][3] if u["id"] in found else ()
            found[u["id"]] = person(u, *which, kind)
    return list(found.values())[:SHOWN], everyone and len(found) <= SHOWN


def context(mid):
    """The messages around one Phoenix shows from its cache, for their reactions' emojis. Its channel: the
    native side's, else the open one."""
    with lock:
        c = channel_of.get(mid) or open_channel.current()
    status, data = call(f"/channels/{c}/messages?around={mid}&limit={CONTEXT}") if c else (404, None)
    answered = 200 <= status < 500 and status != 429
    with lock:
        around[mid] = float("inf") if answered else time.monotonic() + RETRY
        _cap(around)
    if status == 200 and isinstance(data, list):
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


def given(people):
    """How many reactions these people are."""
    return sum(len(which) for _url, _name, _uid, which in people)


def lines():
    most, crowd, hidden = rules()
    out = []
    for k, us in users.items():
        shown = [u for u in us if u[2] not in hidden]
        if not shown or not allowed(k, most, crowd):
            continue
        # how many reacted beside the ones in `us`; not the hidden people, as far as they're known
        left = (counts.get(k) or 0) - given(us) - nameless.get(k, 0)
        fields = [*k, *(f for url, name, uid, _which in shown for f in (url, name, uid))]
        out.append("\t".join(fields + ([f"+{min(left, MOST)}"] if left > 0 else [])))
    return out


def write():
    write_atomic(FILE, "".join(ln + "\n" for ln in lines()))


def keep(msg):
    """Remember where a message is and the emojis of its reactions."""
    if not isinstance(msg, dict) or not msg.get("id"):
        return
    mid = str(msg["id"])
    with lock:
        cid = msg.get("channel_id") or channel_of.get(mid)
        if not cid:
            return  # a partial update of one we never saw
        seen.pop(mid, None)
        seen[mid] = True
        channel_of.pop(mid, None)
        channel_of[mid] = str(cid)
        _cap(channel_of)
        for r in msg.get("reactions") or []:
            if isinstance(r, dict) and isinstance(r.get("emoji"), dict) and key_of(r["emoji"]):
                emojis[(mid, key_of(r["emoji"]))] = r["emoji"]
        _cap(emojis)
        _cap(seen)


def _cap_plain(d):
    while len(d) > KEEP * 2:
        del d[next(iter(d))]


def save():
    try:
        write()
    except OSError:
        pass


def store(mid, emoji, found):
    """Keep who reacted, for the native side."""
    k = (mid, key_of(emoji))
    with lock:
        users.pop(k, None)
        if found:
            users[k] = found
        _cap(users)
        save()


def answered(mid, emoji, found, everyone, before):
    """Keep what Discord said. before: the events there had been when it was asked."""
    k = (mid, key_of(emoji))
    with lock:
        now = latest.get(k, {})
        if everyone and now == before and counts.get(k):
            nameless[k] = max(0, counts[k] - given(found))
        else:
            nameless.pop(k, None)
        people = []  # without those who took it back in the meantime
        for url, name, uid, which in found:
            which = tuple(w for w in which if now.get((uid, w)) is not False)
            if which:
                people.append((url, name, uid, which))
        _cap_plain(nameless)
        store(mid, emoji, people)


def forget(k):
    """A reaction that is gone from its message."""
    for d in (users, counts, nameless, latest, kinds):
        d.pop(k, None)
    variety.get(k[0], set()).discard(k[1])


def ask_again_after(mid, emoji, seconds):
    """seconds: 0 when its count changed, inf when Discord has answered."""
    k = (mid, key_of(emoji))
    with lock:
        not_before.pop(k, None)
        if seconds:
            not_before[k] = time.monotonic() + seconds
        _cap_plain(not_before)


def log_failure(doing):
    """Log the error being handled, but only the first one: the threads go on, and it could come back many
    times a second."""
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
            with lock:
                before = dict(latest.get((mid, key_of(emoji)), {}))
            got = fetch(job)
            if got is None:
                ask_again_after(mid, emoji, RETRY)
            else:
                answered(mid, emoji, *got, before)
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


def follow_rules():
    """Write again when a setting or someone blocked changed."""
    now = rules()
    with lock:
        if now != native["rules"] and native["rules"] is not None and users:
            save()
        native["rules"] = now


def watcher():
    while True:
        on = hooks["plugin_enabled"](NAME)
        try:
            if on:
                follow_rules()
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
    mid, keys, changed = str(msg["id"]), set(), False
    with lock:
        for r in msg.get("reactions") or []:
            if not isinstance(r, dict) or not isinstance(r.get("emoji"), dict):
                continue
            k = (mid, key_of(r["emoji"]))
            keys.add(k[1])
            if k in counts and counts[k] != r.get("count"):
                ask_again_after(mid, r["emoji"], 0)
            if k in users and counts.get(k) != r.get("count"):
                changed = True
                if (r.get("count") or 0) < given(users[k]):
                    del users[k]  # some of them took it back unseen: asked for again when it's on screen
            counts.pop(k, None)
            counts[k] = r.get("count")
            latest.pop(k, None)
            how = r.get("count_details") or {}
            kinds.pop(k, None)
            if how.get("burst"):
                kinds[k] = (0, 1) if how.get("normal") else (1,)
        for key in variety.pop(mid, set()) - keys:
            changed = changed or (mid, key) in users
            forget((mid, key))
        variety[mid] = keys
        _cap(variety)
        _cap_plain(counts)
        _cap_plain(kinds)
        if changed:
            save()


def reacted(data, added):
    """Somebody reacted or took it back, on screen or not. Nothing is asked for: the event says who."""
    mid, emoji, uid = str(data.get("message_id")), data["emoji"], str(data.get("user_id"))
    k, kind = (mid, key_of(emoji)), int(bool(data.get("burst") or data.get("type") == 1))
    with lock:
        said = latest.setdefault(k, {})
        if said.get((uid, kind)) is added:
            return  # the same event again
        said[(uid, kind)] = added
        _cap_plain(latest)
        ask_again_after(mid, emoji, 0)  # if nobody is known for it and it's on screen
        if added:
            emojis[k] = emoji
            _cap(emojis)
            if kind and 1 not in kinds.get(k, ()):
                first = mid in variety and not counts.get(k)
                kinds[k] = (1,) if first else (*kinds.get(k, (0,)), 1)
            elif not kind and kinds.get(k) == (1,):
                kinds[k] = (0, 1)
        if mid in variety:  # else the message wasn't seen yet, nor how many reacted
            if added:
                variety[mid].add(k[1])
            counts[k] = (counts.get(k) or 0) + (1 if added else -1)
            if counts[k] <= 0:
                known = k in users
                forget(k)
                if known:
                    save()
                return
        have = users.get(k)
        if not have:
            return
        people = []
        for url, name, who, which in have:
            if who == uid:
                which = tuple(w for w in which if w != kind) + ((kind,) if added else ())
            if which:
                people.append((url, name, who, which))
        if added and len(people) < SHOWN and all(who != uid for _url, _name, who, _which in people):
            user = (data.get("member") or {}).get("user") or known_user(uid)
            if user and user.get("id"):
                tell([user])
                people.append(person(user, kind))
        store(mid, emoji, people)


def on_response(req, data):
    if req.method == "GET" and MESSAGES.match(req.oncord_path) and isinstance(data, list):
        for msg in data:  # newest first: what's on screen goes first
            remember(msg)
    return False


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event == "READY":
        with lock:
            told.clear()
    elif event == "MESSAGE_CREATE":
        remember(data)  # nobody has reacted yet, so the events count from 0
    elif event == "MESSAGE_UPDATE":
        keep(data)
    elif event == "MESSAGE_DELETE":
        with lock:
            seen.pop(str(data.get("id")), None)
    elif event in ("MESSAGE_REACTION_ADD", "MESSAGE_REACTION_REMOVE") and isinstance(data.get("emoji"), dict):
        reacted(data, event == "MESSAGE_REACTION_ADD")
    elif event == "MESSAGE_REACTION_REMOVE_ALL":
        mid = str(data.get("message_id"))
        with lock:
            for key in {*variety.get(mid, ()), *(k[1] for k in users if k[0] == mid)}:
                forget((mid, key))
            save()
    elif event == "MESSAGE_REACTION_REMOVE_EMOJI" and isinstance(data.get("emoji"), dict):
        mid = str(data.get("message_id"))
        with lock:
            forget((mid, key_of(data["emoji"])))
            save()
    return False
