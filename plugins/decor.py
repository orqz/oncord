import json
import re
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

from mitmproxy import http

from oncord_api import users_in

NAME = "Decor"
DESCRIPTION = "Show avatar decorations made with Decor (asks decor.fieryflames.dev)"
ENABLED_BY_DEFAULT = False

API = "https://decor.fieryflames.dev/api/users?ids="
IMAGES = "https://ugc.decor.fieryflames.dev/"
SKU_ID = "100101099111114"
KEEP = 4 * 3600
CACHE = Path.home() / ".cache/oncord/decor.json"
PRESET = re.compile(r"^/avatar-decoration-presets/([A-Za-z0-9_]+)\.(png|webp|gif)$")

known = {}        # user id -> [asset or None, when asked]
images = {}
_wanted = set()
_lock = threading.Lock()
_wake = threading.Event()

try:
    known = json.loads(CACHE.read_text())
except Exception:
    known = {}


def decorate(user):
    entry = known.get(user.get("id"))
    if not entry:
        if user.get("id"):
            _wanted.add(user["id"])
            _wake.set()
        return False
    asset = entry[0]
    if not asset or (user.get("avatar_decoration_data") or {}).get("sku_id") not in (None, SKU_ID):
        return False
    want = {"asset": asset, "sku_id": SKU_ID, "expires_at": None}
    if user.get("avatar_decoration_data") == want:
        return False
    user["avatar_decoration_data"] = want
    return True


def apply(data):
    changed = False
    for u in users_in(data):
        changed |= decorate(u)
    return changed


def on_dispatch(event, data):
    return apply(data)


def on_response(req, data):
    return apply(data)


def _ask():
    while True:
        _wake.wait()
        _wake.clear()
        time.sleep(1)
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


threading.Thread(target=_ask, daemon=True, name="oncord-decor").start()


def on_cdn(req):
    m = PRESET.match(req.path.split("?")[0])
    if not m or not any(e[0] == m.group(1) for e in known.values()):
        return None
    asset = m.group(1)
    if asset not in images:
        try:
            with urllib.request.urlopen(urllib.request.Request(
                    IMAGES + asset + ".png", headers={"user-agent": "oncord"}), timeout=10) as r:
                images[asset] = r.read()
        except Exception:
            return None
    return http.Response.make(200, images[asset], {"content-type": "image/png",
                                                   "cache-control": "public, max-age=86400"})
