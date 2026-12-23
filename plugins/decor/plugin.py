# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows the avatar decorations people made with Decor (decor.fieryflames.dev).

Decor is asked only about people who write in the channel you have open and those whose profile you open. Phoenix gets
a decoration's picture by its SKU id, so each has a made-up one, and on_cdn answers for it. An asset "a_<hash>" is
animated, its still image has no "a_". It can also be a whole URL: only Decor's own host counts, any other would learn
who is looking.
"""

import hashlib
import json
import re
import threading
import time
import urllib.parse

from mitmproxy import http

from files import write_atomic
from logs import log
from oncord_api import Later, OpenedChannel, Recent, cache_dir, download, later, messages_in, my_id, users_in
from pictures import Pictures
from settings_store import debug

NAME = "Decor"
DESCRIPTION = "Shows avatar decorations from Decor, which gets the IDs of people you see"
CATEGORY = "Profiles"

API = "https://decor.fieryflames.dev/api/users?ids="
CDN_URL = "https://ugc.decor.fieryflames.dev/"
KEEP = 4 * 3600
PEOPLE = 5000  # how many are remembered, the newest
MADE_UP = 2**52  # SKU ids below this are ours: Discord's own passed it in January 2015
PAUSE = 300  # seconds without asking after Decor fails
MAX_ANSWER = 1024 * 1024  # bytes
CACHE = cache_dir() / "decor.json"
BY_SKU = re.compile(r"^/media/v1/collectibles-shop/(\d+)/(static|animated)$")
PRESET = re.compile(r"^/avatar-decoration-presets/([A-Za-z0-9_]+)\.(png|webp|gif)$")  # what has no SKU id
PROFILE = re.compile(r"^/users/(\d+)/profile$")
ASSET = re.compile(r"[A-Za-z0-9_]+")

known = Recent(PEOPLE)  # user id -> [asset or None, when asked]
raw_urls = Recent(PEOPLE)  # token Phoenix sees -> the raw decoration's URL
by_sku = Recent(PEOPLE)  # made-up SKU id -> (asset Phoenix sees, the person's real avatar_decoration_data or None)
pictures = Pictures(keep=200)
opened = OpenedChannel(typing=True)
_wanted = set()
_paused_until = 0.0
_lock = threading.Lock()  # for known and _wanted
_wake = threading.Event()


def load_cache():
    try:
        saved = json.loads(CACHE.read_text(encoding="utf-8"))
        for uid, (asset, when) in saved.items():
            known[uid] = [asset, float(when)]
    except (OSError, ValueError, TypeError, AttributeError):
        pass  # none yet, or damaged: asked again


load_cache()


def raw_token(url):
    token = "decorraw_" + hashlib.sha1(url.encode()).hexdigest()[:20]
    if token not in raw_urls:
        raw_urls[token] = url
    return token


def decoration_for(asset, real=None):
    """The avatar_decoration_data Phoenix gets, None for an asset we don't show. real: the person's own."""
    if not isinstance(asset, str):
        return None
    if asset.startswith(CDN_URL):
        asset = raw_token(asset)
    elif not ASSET.fullmatch(asset):
        return None
    real = real if isinstance(real, dict) else None
    sku = made_up_sku(asset, real)
    by_sku[sku] = (asset, real)
    return {"asset": asset, "sku_id": sku, "expires_at": None}


def made_up_sku(asset, real):
    """The same each time, as Phoenix keeps pictures, and below MADE_UP."""
    key = json.dumps([asset, real and [real.get("sku_id"), real.get("asset")]])
    return str(int(hashlib.sha1(key.encode()).hexdigest()[:13], 16) or 1)


def want(uid, force=False):
    """Have Decor asked about this person, unless it was in the last KEEP seconds."""
    if not uid:
        return
    with _lock:
        entry = known.get(uid)
        if entry and force:
            entry[1] = 0
        if entry and time.time() - entry[1] <= KEEP:
            return
        _wanted.add(uid)
    _wake.set()


def want_authors(messages):
    for m in messages:
        author = m.get("author") or {}
        if not author.get("bot") and not m.get("webhook_id"):
            want(author.get("id"))


def decorate(user):
    entry = known.get(user.get("id"))
    if not entry:
        return False
    now = user.get("avatar_decoration_data")
    real = now
    if isinstance(now, dict) and now.get("sku_id") in by_sku:  # decorated before
        real = by_sku[now["sku_id"]][1]
    data = decoration_for(entry[0], real)
    if data is None or now == data:
        return False  # the real one, if any, stays
    user["avatar_decoration_data"] = data
    return True


def apply(data):
    changed = False
    for u in users_in(data):
        changed |= decorate(u)
    return changed


def on_request(req):
    opened.note(req)


def on_dispatch(event, data):
    if event == "READY":
        me = (data.get("user") or {}).get("id") if isinstance(data, dict) else None
        want(me or my_id(), force=True)
    elif event == "MESSAGE_CREATE":
        want_authors(m for m in messages_in(event, data) if m["channel_id"] == opened.id)
    return apply(data)


def on_resend(event, data):
    """Messages another plugin sends again."""
    return apply(data)


def on_response(req, data):
    path = req.oncord_path
    m = PROFILE.match(path)
    if m:  # a profile was opened
        want(m.group(1), force=True)
    elif opened.HISTORY.match(path):
        want_authors(messages_in(path=path, data=data))
    return apply(data)


def _ask_once():
    global _paused_until
    with _lock:
        todo = list(_wanted)
        _wanted.clear()
    if not todo or time.time() < _paused_until:
        return
    for i in range(0, len(todo), 100):
        ids = todo[i : i + 100]
        try:
            got = json.loads(download(API + urllib.parse.quote(json.dumps(ids)), limit=MAX_ANSWER))
        except Exception:
            log.exception("Decor: a lookup failed, asking again in %d seconds", PAUSE)
            _paused_until = time.time() + PAUSE
            break
        with _lock:
            for u in ids:
                known[u] = [got.get(u) if isinstance(got, dict) else None, time.time()]
        time.sleep(1)
    with _lock:
        text = json.dumps(known)
    try:
        write_atomic(CACHE, text)
    except OSError:
        pass  # asked again after a restart


def _ask():
    """The lookup thread: at most one request a second."""
    while True:
        _wake.wait()
        _wake.clear()
        time.sleep(1)
        _ask_once()


threading.Thread(target=_ask, daemon=True, name="oncord-decor").start()


def image_url(asset, animate):
    """A raw decoration's own link, or a file at Decor, whose still version has no "a_"."""
    if asset in raw_urls:
        return raw_urls[asset]
    name = asset if animate else asset.removeprefix("a_")
    return f"{CDN_URL}{name}.png"


def on_cdn(req):
    path = req.path.split("?")[0]
    m = BY_SKU.match(path)
    if m:
        ours = by_sku.get(m[1])
        if debug():
            log.info("Decor: Phoenix asks for the %s picture %s, %s", m[2], m[1], "Decor's" if ours else "not Decor's")
        if not ours:  # one of Discord's, or made up before a restart
            return http.Response.make(404, b"") if int(m[1]) < MADE_UP else None
        asset, real = ours
        res = pictures.answer(image_url(asset, m[2] == "animated"))
        if isinstance(res, Later):
            return later(lambda: res.work() or real_picture(req, real, m[2]))
        return res or real_picture(req, real, m[2])
    m = PRESET.match(path)
    if not m:
        return None
    asset = m[1]
    with _lock:
        ours = asset in raw_urls or any(e[0] == asset for e in known.values())
    if not ours:
        return None
    animate = (req.query.get("passthrough") or "").lower() == "true"
    return pictures.answer(image_url(asset, animate))


def real_picture(req, real, kind):
    """For when Decor's picture can't be had: the person's real decoration, or none. Discord never sees the
    made-up id."""
    sku = str((real or {}).get("sku_id") or "")
    log.info("Decor: no picture for a decoration, %s", "showing the real one" if sku.isdecimal() else "showing none")
    if not sku.isdecimal():
        return http.Response.make(404, b"")
    req.path = f"/media/v1/collectibles-shop/{sku}/{kind}"
    return None
