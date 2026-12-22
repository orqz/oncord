# SPDX-License-Identifier: GPL-3.0-or-later

import base64
import re

from oncord_api import json_body, send_event, set_json_body

NAME = "FavoriteEmojiFirst"
DESCRIPTION = "Puts your favourite emojis first in the suggestions"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = True

PATH = re.compile(r"^/users/@me/settings-proto/2$")
FAVORITES, FRECENCY = 5, 6
MASK64 = (1 << 64) - 1

raised = {}
latest = [None]


def read_varint(buf, i):
    n = shift = 0
    while True:
        if i >= len(buf):
            raise ValueError("truncated varint")
        b = buf[i]
        i += 1
        n |= (b & 0x7F) << shift
        if not b & 0x80:
            return n, i
        shift += 7
        if shift > 63:
            raise ValueError("varint too long")


def varint(n):
    n &= MASK64
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def fields(buf):
    """[(field number, wire type, value)]: an int for varints, bytes otherwise."""
    out, i = [], 0
    while i < len(buf):
        tag, i = read_varint(buf, i)
        num, wt = tag >> 3, tag & 7
        if wt == 0:
            v, i = read_varint(buf, i)
        elif wt == 1:
            v, i = buf[i : i + 8], i + 8
        elif wt == 2:
            n, i = read_varint(buf, i)
            v, i = buf[i : i + n], i + n
        elif wt == 5:
            v, i = buf[i : i + 4], i + 4
        else:
            raise ValueError(f"wire type {wt}")
        if i > len(buf) or num == 0:
            raise ValueError("truncated field")
        out.append((num, wt, v))
    return out


def encode(fs):
    out = bytearray()
    for num, wt, v in fs:
        out += varint(num << 3 | wt)
        if wt == 0:
            out += varint(v)
        elif wt == 2:
            out += varint(len(v)) + v
        else:
            out += v
    return bytes(out)


def signed(n):
    return n - (1 << 64) if n >= 1 << 63 else n


def get_int(fs, num):
    return next((signed(v) for n, wt, v in fs if n == num and wt == 0), None)


def set_int(fs, num, value):
    fs = [f for f in fs if f[0] != num]
    if value is not None:
        fs.append((num, 0, value))
        fs.sort(key=lambda f: f[0])
    return fs


def favorites(top):
    out = []
    for num, wt, v in top:
        if num == FAVORITES and wt == 2:
            out += [e.decode("utf-8", "replace") for n, w, e in fields(v) if n == 1 and w == 2]
    return out


def emoji_entries(top):
    """{key: FrecencyItem fields} from emoji_frecency, in order."""
    entries = {}
    for num, wt, v in top:
        if num == FRECENCY and wt == 2:
            for n, w, entry in fields(v):
                if n != 1 or w != 2:
                    continue
                ef = fields(entry)
                key = next((x.decode("utf-8", "replace") for k, t, x in ef if k == 1 and t == 2), None)
                item = next((x for k, t, x in ef if k == 2 and t == 2), b"")
                if key is not None:
                    entries[key] = fields(item)
    return entries


def with_entries(top, entries):
    body = b"".join(encode([(1, 2, encode([(1, 2, k.encode()), (2, 2, encode(item))]))]) for k, item in entries.items())
    out, placed = [], False
    for f in top:
        if f[0] == FRECENCY:
            if not placed:
                out.append((FRECENCY, 2, body))
                placed = True
        else:
            out.append(f)
    if not placed:
        out.append((FRECENCY, 2, body))
        out.sort(key=lambda f: f[0])
    return out


def raise_favorites(blob):
    latest[0] = lower_favorites(blob) or blob
    top = fields(blob)
    favs = list(dict.fromkeys(favorites(top)))
    if not favs:
        return None
    entries = emoji_entries(top)
    others = [k for k in entries if k not in favs]
    top_f = max([get_int(entries[k], 3) or 0 for k in others] + [0])
    top_s = max([get_int(entries[k], 4) or 0 for k in others] + [0])
    for i, key in enumerate(favs):
        item = entries.get(key)
        added = item is None
        item = item or []
        want_f = top_f + len(favs) - i
        want_s = top_s + len(favs) - i
        old = raised.get(key)
        cur_f, cur_s = get_int(item, 3), get_int(item, 4)
        orig_f = old["frecency"][0] if old and cur_f == old["frecency"][1] else cur_f
        orig_s = old["score"][0] if old and cur_s == old["score"][1] else cur_s
        item = set_int(set_int(item, 3, want_f), 4, want_s)
        entries[key] = item
        raised[key] = {
            "frecency": (orig_f, want_f),
            "score": (orig_s, want_s),
            "added": added or bool(old and old["added"]),
        }
    return encode(with_entries(top, entries))


def lower_favorites(blob):
    if not raised:
        return None
    top = fields(blob)
    entries = emoji_entries(top)
    changed = False
    for key, r in list(raised.items()):
        item = entries.get(key)
        if item is None:
            continue
        restored = True
        for num, name in ((3, "frecency"), (4, "score")):
            orig, ours = r[name]
            if get_int(item, num) == ours:
                item = set_int(item, num, orig)
                changed = True
            else:
                restored = False
        if r["added"] and restored and not get_int(item, 1):
            del entries[key]
            changed = True
        else:
            entries[key] = item
    return encode(with_entries(top, entries)) if changed else None


def rewrite(container, key, fn):
    try:
        new = fn(base64.b64decode(container[key]))
    except Exception:
        return False
    if new is None:
        return False
    container[key] = base64.b64encode(new).decode()
    return True


# ---------------------------------------------------------------- hooks


def on_response(req, data):
    if req.method == "GET" and PATH.match(req.oncord_path) and isinstance(data, dict) and data.get("settings"):
        return rewrite(data, "settings", raise_favorites)
    return False


def on_dispatch(event, data):
    if event != "USER_SETTINGS_PROTO_UPDATE" or not isinstance(data, dict):
        return False
    s = data.get("settings")
    if isinstance(s, dict) and s.get("type") == 2 and s.get("proto"):
        return rewrite(s, "proto", raise_favorites)
    return False


def on_request(req):
    if req.method == "PATCH" and PATH.match(req.oncord_path):
        body = json_body(req)
        if isinstance(body, dict) and body.get("settings"):
            if rewrite(body, "settings", lower_favorites):
                set_json_body(req, body)
            keep_latest(body["settings"])
    return None


def keep_latest(settings):
    try:
        blob = base64.b64decode(settings)
        if any(num == FRECENCY for num, _wt, _v in fields(blob)):
            latest[0] = blob
    except Exception:
        pass


def on_switch(on):
    if on or not raised or latest[0] is None:
        return
    scores = [f for f in fields(latest[0]) if f[0] == FRECENCY] or [(FRECENCY, 2, b"")]
    send_event(
        "USER_SETTINGS_PROTO_UPDATE",
        {"partial": True, "settings": {"type": 2, "proto": base64.b64encode(encode(scores)).decode()}},
    )
    raised.clear()
