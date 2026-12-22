# SPDX-License-Identifier: GPL-3.0-or-later

import json
import os
import re
import sys
import threading
import time

from mitmproxy import http

from files import write_atomic
from oncord_api import data_dir, download, log_line, my_id

NAME = "OncordBadges"
DESCRIPTION = "Shows the badges of oncord's developers and contributors"
LABEL = "oncord Badges"
CATEGORY = "Profiles"
ENABLED_BY_DEFAULT = True

SITE = "https://oncord.dev"
LIST_URL = SITE + "/badges.json"
ICON_URL = SITE + "/badges/{}"  # + one of KINDS
KINDS = (".png", ".webp")
PREFIX = "oncord_"  # Discord's icon names are hashes; ours can't clash with them
REFRESH = 4 * 3600
DATA = data_dir()
CACHE = DATA / "badges.json"
ICONS = DATA / "badges"
PROFILE = re.compile(r"^/users/(\d+|@me)/profile$")
ICON = re.compile(r"^/badge-icons/" + PREFIX + r"([a-z0-9_-]{1,40})\.(?:png|webp|jpg|jpeg|gif)$")
SAFE_ID = re.compile(r"^\d{1,25}$")

badges = {}  # user id -> [badge, ...] (oncord's format)
images = {}
_started = False
_lock = threading.Lock()


def fetch(url, timeout=8):
    return download(url, timeout=timeout)


def clean(raw):
    """Keep only well-formed entries of a downloaded list."""
    out = {}
    if not isinstance(raw, dict):
        return out
    for uid, items in raw.items():
        if not (isinstance(uid, str) and SAFE_ID.match(uid) and isinstance(items, list)):
            continue
        good = []
        for b in items:
            if (
                isinstance(b, dict)
                and isinstance(b.get("id"), str)
                and isinstance(b.get("icon"), str)
                and re.fullmatch(r"[a-z0-9_-]{1,40}", b["icon"])
            ):
                good.append({"id": b["id"], "description": str(b.get("description") or b["id"]), "icon": b["icon"]})
        if good:
            out[uid] = good
    return out


def load_cache():
    global badges
    try:
        badges = clean(json.loads(CACHE.read_text(encoding="utf-8")))
    except Exception:
        pass


def refresh():
    """Download the list; on an error keep the one we have."""
    global badges
    try:
        got = clean(json.loads(fetch(LIST_URL)))
    except Exception as e:
        log_line(f"OncordBadges: could not download the list ({e})")
        return False
    badges = got
    try:
        write_atomic(CACHE, json.dumps(got))
    except Exception:
        pass
    return True


def _loop():
    while True:
        refresh()
        time.sleep(REFRESH)


def start():
    global _started
    with _lock:
        if _started:
            return
        _started = True
    if "pytest" in sys.modules or os.environ.get("ONCORD_NO_NATIVE_BRIDGE"):
        return
    threading.Thread(target=_loop, daemon=True, name="oncord-badges").start()


load_cache()


def discord_badge(b):
    """oncord's entry -> a badge in Discord's profile format."""
    return {"id": b["id"], "description": b["description"], "icon": PREFIX + b["icon"], "link": SITE}


def on_dispatch(event, data):
    start()
    return False


def on_response(req, data):
    start()
    m = PROFILE.match(getattr(req, "oncord_path", "") or "")
    if not m or req.method != "GET" or not isinstance(data, dict):
        return False
    uid = m.group(1)
    if uid == "@me":
        uid = my_id() or ""
    ours = badges.get(uid)
    if not ours:
        return False
    have = data.get("badges")
    if not isinstance(have, list):
        have = data["badges"] = []
    seen = {b.get("id") for b in have if isinstance(b, dict)}
    added = [discord_badge(b) for b in ours if b["id"] not in seen]
    have[:0] = added  # in front of Discord's, like Vencord's BadgePosition.START
    return bool(added)


def image_type(data):
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def icon_bytes(name):
    if name in images:
        return images[name]
    for kind in KINDS:  # saved earlier
        try:
            data = (ICONS / (name + kind)).read_bytes()
        except Exception:
            continue
        if image_type(data):
            images[name] = data
            return data
    for kind in KINDS:
        try:
            data = fetch(ICON_URL.format(name) + kind)
        except Exception:
            continue
        if not image_type(data):
            continue
        images[name] = data
        try:
            ICONS.mkdir(parents=True, exist_ok=True)
            (ICONS / (name + kind)).write_bytes(data)
        except Exception:
            pass
        return data
    log_line(f"OncordBadges: could not download icon {name}")
    return None


def on_cdn(req):
    m = ICON.match(req.path.split("?")[0])
    if not m:
        return None
    data = icon_bytes(m.group(1))
    if data is None:
        return None
    return http.Response.make(200, data, {"content-type": image_type(data), "cache-control": "public, max-age=86400"})
