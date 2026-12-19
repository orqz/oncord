import hashlib
import json
import re
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

from mitmproxy import http

from oncord_api import my_id, users_in

NAME = "Decor"
DESCRIPTION = "Create and use your own custom avatar decorations, or pick your favorite from the presets."
ENABLED_BY_DEFAULT = False

API = "https://decor.fieryflames.dev/api/users?ids="
CDN_URL = "https://ugc.decor.fieryflames.dev/"
SKU_ID = "100101099111114"
RAW_SKU_ID = "11497119"
KEEP = 4 * 3600
CACHE = Path.home() / ".cache/oncord/decor.json"
PRESET = re.compile(r"^/avatar-decoration-presets/([A-Za-z0-9_]+)\.(png|webp|gif)$")
PROFILE = re.compile(r"^/users/(\d+)/profile$")

known = {}        # user id -> [asset or None, when asked]
images = {}
raw_urls = {}     # token Phoenix sees -> the raw decoration's URL
_wanted = set()
_lock = threading.Lock()
_wake = threading.Event()

try:
    known = json.loads(CACHE.read_text())
except Exception:
    known = {}


def raw_token(url):
    token = "decorraw_" + hashlib.sha1(url.encode()).hexdigest()[:20]
    raw_urls[token] = url
    return token


def decoration_for(asset):
    if asset.startswith(("https://", "http://")):
        return {"asset": raw_token(asset), "sku_id": RAW_SKU_ID, "expires_at": None}
    return {"asset": asset, "sku_id": SKU_ID, "expires_at": None}


def want(uid, force=False):
    if not uid:
        return
    with _lock:
        if force and uid in known:
            known[uid] = [known[uid][0], 0]
        _wanted.add(uid)
    _wake.set()


def decorate(user):
    entry = known.get(user.get("id"))
    if not entry:
        want(user.get("id"))
        return False
    if time.time() - entry[1] > KEEP:
        want(user["id"])
    asset = entry[0]
    if not asset or not isinstance(asset, str):
        return False
    data = decoration_for(asset)
    if user.get("avatar_decoration_data") == data:
        return False
    user["avatar_decoration_data"] = data
    return True


def apply(data):
    changed = False
    for u in users_in(data):
        changed |= decorate(u)
    return changed


def on_dispatch(event, data):
    if event == "READY":
        me = (data.get("user") or {}).get("id") if isinstance(data, dict) else None
        want(me or my_id(), force=True)
    return apply(data)


def on_response(req, data):
    m = PROFILE.match(getattr(req, "oncord_path", "") or "")
    if m:
        want(m.group(1), force=True)
    return apply(data)


def _ask_once():
    now = time.time()
    with _lock:
        todo = [u for u in _wanted if now - known.get(u, [None, 0])[1] > KEEP]
        _wanted.clear()
    for i in range(0, len(todo), 100):
        ids = todo[i:i + 100]
        try:
            url = API + urllib.parse.quote(json.dumps(ids))
            with urllib.request.urlopen(urllib.request.Request(
                    url, headers={"user-agent": "oncord"}), timeout=10) as r:
                got = json.loads(r.read())
        except Exception:
            continue
        for u in ids:
            known[u] = [got.get(u) if isinstance(got, dict) else None, now]
        time.sleep(1)
    try:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        tmp = CACHE.with_suffix(".tmp")
        tmp.write_text(json.dumps(known))
        tmp.replace(CACHE)
    except Exception:
        pass


def _ask():
    while True:
        _wake.wait()
        _wake.clear()
        time.sleep(1)
        _ask_once()


threading.Thread(target=_ask, daemon=True, name="oncord-decor").start()


def image_url(asset, animate):
    if asset in raw_urls:
        return raw_urls[asset]
    parts = asset.split("_")
    if asset.startswith("a_") and not animate:
        parts.pop(0)
    return CDN_URL + "_".join(parts) + ".png"


def image_key(url):
    return url[len(CDN_URL):-4] if url.startswith(CDN_URL) and url.endswith(".png") else url


def on_cdn(req):
    m = PRESET.match(req.path.split("?")[0])
    if not m:
        return None
    asset = m.group(1)
    if asset not in raw_urls and not any(e[0] == asset for e in known.values()):
        return None
    animate = (req.query.get("passthrough") or "").lower() == "true"
    url = image_url(asset, animate)
    key = image_key(url)
    if key not in images:
        try:
            with urllib.request.urlopen(urllib.request.Request(
                    url, headers={"user-agent": "oncord"}), timeout=10) as r:
                images[key] = r.read()
        except Exception:
            return None
    return http.Response.make(200, images[key], {"content-type": "image/png",
                                                 "cache-control": "public, max-age=86400"})
