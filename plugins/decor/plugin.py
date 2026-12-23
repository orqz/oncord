# SPDX-License-Identifier: GPL-3.0-or-later

import hashlib
import json
import re
import threading
import time
import urllib.parse

from files import write_atomic
from logs import log
from oncord_api import OpenedChannel, Recent, cache_dir, download, messages_in, my_id, users_in
from pictures import Pictures

NAME = "Decor"
DESCRIPTION = "Shows the avatar decorations people chose at Decor"
CATEGORY = "Profiles"

API = "https://decor.fieryflames.dev/api/users?ids="
CDN_URL = "https://ugc.decor.fieryflames.dev/"
SKU_ID = "100101099111114"
RAW_SKU_ID = "11497119"
KEEP = 4 * 3600
PEOPLE = 5000  # how many are remembered, the newest
PAUSE = 300  # seconds without asking after Decor fails
MAX_ANSWER = 1024 * 1024  # bytes
CACHE = cache_dir() / "decor.json"
PRESET = re.compile(r"^/avatar-decoration-presets/([A-Za-z0-9_]+)\.(png|webp|gif)$")
PROFILE = re.compile(r"^/users/(\d+)/profile$")
ASSET = re.compile(r"[A-Za-z0-9_]+")

known = Recent(PEOPLE)  # user id -> [asset or None, when asked]
raw_urls = Recent(PEOPLE)  # token Phoenix sees -> the raw decoration's URL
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


def decoration_for(asset):
    if not isinstance(asset, str):
        return None
    if asset.startswith(CDN_URL):
        return {"asset": raw_token(asset), "sku_id": RAW_SKU_ID, "expires_at": None}
    if ASSET.fullmatch(asset):
        return {"asset": asset, "sku_id": SKU_ID, "expires_at": None}
    return None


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
    data = decoration_for(entry[0]) if entry else None
    if data is None or user.get("avatar_decoration_data") == data:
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
    if asset in raw_urls:
        return raw_urls[asset]
    name = asset if animate else asset.removeprefix("a_")
    return f"{CDN_URL}{name}.png"


def on_cdn(req):
    m = PRESET.match(req.path.split("?")[0])
    if not m:
        return None
    asset = m.group(1)
    with _lock:
        ours = asset in raw_urls or any(e[0] == asset for e in known.values())
    if not ours:
        return None
    animate = (req.query.get("passthrough") or "").lower() == "true"
    return pictures.answer(image_url(asset, animate))
