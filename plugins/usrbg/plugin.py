# SPDX-License-Identifier: GPL-3.0-or-later

import json
import re
import threading
import time
import urllib.request

from mitmproxy import http

from oncord_api import Recent, cache_dir, define_settings

NAME = "USRBG"
DESCRIPTION = "Shows free profile banners from the USRBG project"
CATEGORY = "Profiles"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = True

API_URL = "https://usrbg.is-hardly.online/users"
STAND_IN = "a_75737262672062616e6e657220686173"  # "usrbg banner has" in hex, so never a real hash
REFRESH = 6 * 3600
TIMEOUT = 15
CACHE = cache_dir() / "usrbg.json"
PROFILE = re.compile(r"^/users/(\d+|@me)/profile$")
BANNER = re.compile(r"^/banners/(\d+)/" + STAND_IN + r"\.(png|jpg|jpeg|webp|gif)$")
KEEP_IMAGES = 64

SETTINGS = define_settings(
    NAME,
    {
        "nitroFirst": {
            "type": "select",
            "label": "Which banner wins",
            "description": "Which banner shows when someone has both",
            "default": True,
            "options": [(True, "Nitro banner"), (False, "USRBG banner")],
        },
        "voiceBackground": {
            "type": "bool",
            "label": "Voice background",
            "description": "Use those banners behind people in voice calls too",
            "default": True,
            "hidden": True,
        },
    },
)

data = {"list": None, "at": 0.0, "loading": False}
images = Recent(KEEP_IMAGES)
lock = threading.Lock()


def fetch(url):  # tests replace this and _run
    with urllib.request.urlopen(urllib.request.Request(url, headers={"user-agent": "oncord"}), timeout=TIMEOUT) as r:
        return r.read(), r.headers.get("content-type") or ""


def _run(fn):
    threading.Thread(target=fn, daemon=True, name="oncord-usrbg").start()


def load_cache():
    if data["list"] is None:
        try:
            saved = json.loads(CACHE.read_text(encoding="utf-8"))
            if isinstance(saved.get("list"), dict) and isinstance(saved["list"].get("users"), dict):
                data["list"], data["at"] = saved["list"], 0.0
        except Exception:
            pass


def refresh(force=False):
    """Download the list in the background when it's old."""
    load_cache()
    with lock:
        if data["loading"] or (not force and data["at"] and time.time() - data["at"] < REFRESH):
            return
        data["loading"] = True

    def work():
        try:
            raw, _ = fetch(API_URL)
            got = json.loads(raw)
            if isinstance(got, dict) and isinstance(got.get("users"), dict):
                data["list"], data["at"] = got, time.time()
                try:
                    CACHE.parent.mkdir(parents=True, exist_ok=True)
                    CACHE.write_text(json.dumps({"list": got}), encoding="utf-8")
                except Exception:
                    pass
            else:
                data["at"] = time.time() - REFRESH + 600
        except Exception:
            data["at"] = time.time() - REFRESH + 600
        finally:
            data["loading"] = False

    _run(work)


def image_url(uid):
    d = data["list"] or {}
    etag = (d.get("users") or {}).get(uid)
    if not etag:
        return None
    return "{}/{}/{}{}?{}".format(d.get("endpoint"), d.get("bucket"), d.get("prefix") or "", uid, etag)


def on_dispatch(event, d):
    if event == "READY":
        refresh()
    return False


def on_response(req, d):
    m = PROFILE.match(getattr(req, "oncord_path", "") or "")
    if req.method != "GET" or not m or not isinstance(d, dict):
        return False
    refresh()
    user = d.get("user") if isinstance(d.get("user"), dict) else None
    uid = str((user or {}).get("id") or m.group(1))
    if not image_url(uid):
        return False
    prof = d.get("user_profile") if isinstance(d.get("user_profile"), dict) else None
    own = [x.get("banner") for x in (user, prof) if x and x.get("banner") and x.get("banner") != STAND_IN]
    if own and SETTINGS.store.nitroFirst:
        return False
    for x in (user, prof):
        if x is not None:
            x["banner"] = STAND_IN
    if prof is None:
        d["user_profile"] = {"banner": STAND_IN}
    return True


def on_cdn(req):
    m = BANNER.match(req.path.split("?")[0])
    if not m:
        return None
    uid = m.group(1)
    if uid not in images:
        url = image_url(uid)
        if not url:
            return None
        try:
            body, ctype = fetch(url)
        except Exception:
            return None
        images[uid] = (body, ctype or "image/png")
    images.move_to_end(uid)
    body, ctype = images[uid]
    return http.Response.make(200, body, {"content-type": ctype, "cache-control": "public, max-age=86400"})


def on_command(args):
    if args.strip().lower() == "refresh":
        refresh(force=True)
        return "Asking USRBG for the list again."
    load_cache()
    n = len((data["list"] or {}).get("users") or {})
    return "USRBG knows {} banners.{}".format(n, "" if data["at"] else " (list not downloaded yet: `usrbg refresh`)")
