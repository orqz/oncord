# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows the free banners of usrbg.is-hardly.online on profiles.

The list of everyone with a banner is downloaded and matched here, so USRBG only sees whose banner you load. A profile on it gets a
stand-in banner hash, and the CDN request for that hash is answered with the image. The hash is an animated one (a_), so
GIF banners play.
"""

import json
import re
import threading
import time

from files import write_atomic
from logs import log, what
from oncord_api import cache_dir, define_settings, download
from pictures import LIMIT, Pictures

NAME = "USRBG"
DESCRIPTION = "Shows free profile banners from the USRBG project"
CATEGORY = "Profiles"
RESTART_NEEDED = True

API_URL = "https://usrbg.is-hardly.online/users"
STAND_IN = "a_75737262672062616e6e657220686173"  # "usrbg banner has" in hex, so never a real hash
REFRESH = 6 * 3600
TIMEOUT = 15
CACHE = cache_dir() / "usrbg.json"
PROFILE = re.compile(r"^/users/(\d+|@me)/profile$")
BANNER = re.compile(r"^/banners/(\d+)/" + STAND_IN + r"\.(png|jpg|jpeg|webp|gif)$")
LIST_LIMIT = 50 * 1024 * 1024  # bytes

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
    },
)

data = {"list": None, "at": 0.0, "loading": False}
pictures = Pictures(keep=32)
lock = threading.Lock()


def fetch(url, limit=LIMIT):  # tests replace this and _run
    if not url.startswith("https://"):
        raise ValueError("not an https address")  # the list says where the pictures are
    return download(url, timeout=TIMEOUT, limit=limit + 1)


def _run(fn):
    threading.Thread(target=fn, daemon=True, name="oncord-usrbg").start()


def load_cache():
    if data["list"] is not None:
        return
    try:
        saved = json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):  # not there yet, or broken: the download replaces it
        return
    if isinstance(saved, dict) and is_list(saved.get("list")):
        data["list"] = saved["list"]  # usable until the new one is here


def is_list(got):
    return isinstance(got, dict) and isinstance(got.get("users"), dict)


def refresh():
    """Download the list in the background when it's old."""
    with lock:
        if data["loading"] or (data["at"] and time.time() - data["at"] < REFRESH):
            return
        data["loading"] = True

    def work():
        load_cache()
        data["at"] = time.time() - REFRESH + 600  # if this fails: try again in 10 minutes
        try:
            got = json.loads(fetch(API_URL, LIST_LIMIT))
            if not is_list(got):
                raise ValueError("not a list of banners")
            data["list"], data["at"] = got, time.time()
            write_atomic(CACHE, json.dumps({"list": got}))
        except (OSError, ValueError) as error:
            log.warning("USRBG: the list of banners wasn't downloaded or saved: %s", what(error))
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
    m = PROFILE.match(req.oncord_path)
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
    url = image_url(m.group(1)) if m else None
    return pictures.answer(url, fetch) if url else None
