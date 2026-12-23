# SPDX-License-Identifier: GPL-3.0-or-later
"""Keeps Phoenix from asking Discord about the channels ShowHiddenChannels adds.

native.c writes their ids to native-hidden-channels.txt before Phoenix lists them, and requests about them are
answered here with "no access". In core, because the list may still show them after the plugin is switched off.
"""

import json
import re
import threading
from urllib.parse import unquote

from mitmproxy import http

import oncord_native
from discord_data import OBFUSCATED
from local_only import BATCHES
from logs import log, where

FILE = oncord_native.DIR / "native-hidden-channels.txt"
IDENTIFY, PRESENCE, RESUME = 2, 3, 6
_ID = re.compile(r"(?<!\d)\d{17,20}(?!\d)")

_lock = threading.Lock()
_read = {"stamp": None, "channels": {}}
_opened = set()  # channels Discord has sent in full since then


def listed():
    """{channel id: {"guild", "type", "obfuscated", "allowed", "denied", "people", "name"}} of the channels
    listed now."""
    with _lock:
        try:
            st = FILE.stat()
            stamp = (st.st_mtime_ns, st.st_size, st.st_ino)
            if stamp != _read["stamp"]:
                channels = _parse(FILE.read_text(encoding="utf-8", errors="replace"))
                _read.update(stamp=stamp, channels=channels)
        except FileNotFoundError:
            return {}
        except OSError as e:  # keep to what was read last
            log.warning("could not read %s: %s", FILE.name, e)
        channels = _read["channels"]
    if not channels or not oncord_native._alive(FILE):  # the first line is that Phoenix's pid
        return {}
    return {cid: c for cid, c in channels.items() if cid not in _opened}


def _parse(text):
    channels = {}
    for line in text.splitlines()[1:]:
        cid, guild, kind, flag, allowed, denied, people, name = (line.split("\t") + [""] * 8)[:8]
        if cid.isdigit():
            channels[cid] = {
                "guild": guild,
                "type": int(kind) if kind.isdigit() else None,
                "obfuscated": flag == "o",
                "allowed": [r for r in allowed.split(",") if r],
                "denied": [r for r in denied.split(",") if r],
                "people": int(people) if people.isdigit() else 0,
                "name": name,
            }
    return channels


def on_dispatch(event, d):
    """Discord sends a channel again, in full, when you get access to it."""
    if event not in ("CHANNEL_CREATE", "CHANNEL_UPDATE") or not isinstance(d, dict):
        return
    cid = str(d.get("id"))
    if int(d.get("flags") or 0) & OBFUSCATED:
        _opened.discard(cid)
    elif listed().get(cid, {}).get("obfuscated"):
        _opened.add(cid)


def keep_home(req):
    """The answer to a request about a hidden channel, or None if it may be sent."""
    hidden = listed()
    if not hidden:
        return None
    path = getattr(req, "oncord_path", None) or req.path.split("?")[0]
    if not any(i in hidden for i in _ID.findall(unquote(req.path))):
        if not BATCHES.fullmatch(path) or not any(i in hidden for i in _ID.findall(req.get_text(strict=False) or "")):
            return None
        left = without(json.loads(req.content), hidden)
        if left:
            req.content = json.dumps(left, separators=(",", ":"), ensure_ascii=False).encode()
            return None
    log.info("a hidden channel, not sent: %s %s", req.method, where(path))
    if path == "/channels/preload-messages":
        return http.Response.make(200, b"[]", {"content-type": "application/json"})
    if BATCHES.fullmatch(path):
        return http.Response.make(204, b"")
    body = {"message": "Missing Access", "code": 50001}
    return http.Response.make(403, json.dumps(body).encode(), {"content-type": "application/json"})


def may_send(payload):
    """Check a message Phoenix sends over the gateway: (True, changed) with hidden channels taken out, or
    (False, False) if it is only about one (joining its voice)."""
    if payload.get("op") in (IDENTIFY, PRESENCE, RESUME):
        return True, False
    hidden = listed()
    if not hidden or not any(i in hidden for i in _ID.findall(json.dumps(payload))):
        return True, False
    left = without(payload.get("d"), hidden)
    if left is None:
        return False, False
    payload["d"] = left
    return True, True


def without(value, hidden):
    """None if value is about a hidden channel as a whole, or nothing is left."""
    if isinstance(value, list):
        left = [i for i in (without(v, hidden) for v in value) if i is not None]
        return left if left or not value else None
    if isinstance(value, dict):
        if any(str(value.get(key)) in hidden for key in ("id", "channel_id")):
            return None
        out = {}
        for key, item in value.items():
            left = None if key in hidden else without(item, hidden)
            if left is not None or item is None:
                out[key] = left
        return out if out or not value else None
    return None if str(value) in hidden else value


def refuse(req):
    """For when the check above failed: better one lost request than one about a hidden channel."""
    log.exception("could not check %s %s for hidden channels, so it was not sent", req.method, where(req.path))
    return http.Response.make(403, b"")


def about(cid):
    return listed().get(str(cid))
