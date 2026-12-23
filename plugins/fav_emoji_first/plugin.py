# SPDX-License-Identifier: GPL-3.0-or-later

import base64
import json
import re
import threading
import time

import oncord_api
from files import write_atomic
from logs import log, what
from oncord_api import api, block, data_dir, json_body, my_id, send_event, set_json_body, user_action

NAME = "FavoriteEmojiFirst"
DESCRIPTION = "Puts your favourite emojis first in the suggestions"
CATEGORY = "Chat"
RESTART_NEEDED = True

PATH = re.compile(r"^/users/@me/settings-proto/2$")
FAVORITES, FRECENCY = 5, 6  # favorite_emojis, emoji_frecency; in its FrecencyItems 3 is the frecency, 4 the score
MASK64 = (1 << 64) - 1

FILE = data_dir() / "emoji-scores.json"
lock = threading.RLock()


def load():
    try:
        kept = json.loads(FILE.read_text(encoding="utf-8"))
        return {str(who): {str(k): [*map(_number, v)] for k, v in emojis.items()} for who, emojis in kept.items()}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}


def _number(value):
    return None if value is None else int(value)


# account id -> {emoji key: [its own frecency, its own score (None: it has none), the frecency we gave, the
# score]}
raised = load()
favs_of = {}
scores_of = {}


def save():
    write_atomic(FILE, json.dumps(raised))


def account():
    """Whose settings these are. Not known after the proxy restarted under a running Discord, but the file
    may tell."""
    return my_id() or (next(iter(raised)) if len(raised) == 1 else None)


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


def raise_favorites(blob, partial=False):
    me = my_id()
    top = fields(blob)
    seen = {num for num, _wt, _v in top}
    if me is None or (partial and not seen & {FAVORITES, FRECENCY}):
        return None
    if FAVORITES in seen or not partial:
        favs_of[me] = list(dict.fromkeys(favorites(top)))
    if FRECENCY in seen or not partial:
        scores_of[me] = own_scores(top)
    if me not in favs_of or me not in scores_of:
        return None
    favs = favs_of[me]
    entries = emoji_entries([(FRECENCY, 2, scores_of[me])])
    others = [item for key, item in entries.items() if key not in favs]
    top_f, top_s = (max([get_int(item, num) or 0 for item in others] + [0]) for num in (3, 4))
    ours = {}
    for i, key in enumerate(favs):
        item = entries.get(key, [])
        want_f, want_s = top_f + len(favs) - i, top_s + len(favs) - i
        ours[key] = [get_int(item, 3), get_int(item, 4), want_f, want_s]
        entries[key] = set_int(set_int(item, 3, want_f), 4, want_s)
    with lock:
        before = raised.get(me, {})
        kept = {**before, **ours}
        if kept != before:
            write_atomic(FILE, json.dumps({**raised, me: kept}))
            raised[me] = kept
    if not favs and FRECENCY in seen:
        return None
    return encode(with_entries(top, entries))


def own_scores(top):
    return b"".join(v for num, wt, v in top if num == FRECENCY and wt == 2)


def lower_favorites(blob):
    """Put back the account's own scores in settings Phoenix saves. None: nothing of ours was in them."""
    me = account()
    if me is None:
        raise ValueError("whose settings are these?")
    top = fields(blob)
    entries = emoji_entries(top)
    favs = favs_of.get(me)
    changed = False
    for key, (own_f, own_s, our_f, our_s) in raised.get(me, {}).items():
        item = entries.get(key)
        if item is None:
            continue
        # no longer a favourite: it has scores of its own again, unless they are still exactly ours
        if favs is not None and key not in favs and get_int(item, 3) != our_f and get_int(item, 4) != our_s:
            continue
        item = set_int(set_int(item, 3, own_f), 4, own_s)
        if own_f is None and own_s is None and not any(num in (1, 2) and v for num, _wt, v in item):
            del entries[key]  # we added it, and it was never used
        else:
            entries[key] = item
        changed = True
    return encode(with_entries(top, entries)) if changed else None


def rewrite(container, key, partial=False):
    try:
        new = raise_favorites(base64.b64decode(container[key]), partial)
    except (OSError, ValueError) as error:
        log.warning("FavoriteEmojiFirst: Phoenix gets the real scores (%s)", what(error))
        return False
    if new is None:
        return False
    container[key] = base64.b64encode(new).decode()
    return True


def on_response(req, data):
    if req.method == "GET" and PATH.match(req.oncord_path) and isinstance(data, dict) and data.get("settings"):
        return rewrite(data, "settings")
    return False


def on_dispatch(event, data):
    if event != "USER_SETTINGS_PROTO_UPDATE" or not isinstance(data, dict):
        return False
    s = data.get("settings")
    if isinstance(s, dict) and s.get("type") == 2 and s.get("proto"):
        return rewrite(s, "proto", bool(data.get("partial")))
    return False


def on_request(req):
    if req.method != "PATCH" or not PATH.match(req.oncord_path) or not raised:
        return None
    try:
        body = json_body(req)
        blob = base64.b64decode(body["settings"], validate=True)
        new = lower_favorites(blob)
        top = fields(new or blob)
    except Exception:  # whatever it is: this save could have our scores in it
        log.exception("FavoriteEmojiFirst: a save that couldn't be checked wasn't sent")
        return block(503)
    if new is not None:
        body["settings"] = base64.b64encode(new).decode()
        set_json_body(req, body)
    if any(num == FRECENCY for num, _wt, _v in top):
        scores_of[account()] = own_scores(top)
    return None


def give_back(me):
    """Give Phoenix the account's own emoji scores. False if they aren't known."""
    scores = scores_of.get(me)
    if scores is None:
        status, data = api("GET", "/users/@me/settings-proto/2")
        if status != 200:
            return False
        scores = own_scores(fields(base64.b64decode(data["settings"])))
    proto = base64.b64encode(encode([(FRECENCY, 2, scores)])).decode()
    send_event("USER_SETTINGS_PROTO_UPDATE", {"partial": True, "settings": {"type": 2, "proto": proto}})
    with lock:
        for known in (raised, scores_of, favs_of):
            known.pop(me, None)
        save()
    return True


def give_back_later(me):
    while not oncord_api.hooks["plugin_enabled"](NAME):
        if oncord_api.hooks["connected"]() and my_id() == me and give_back(me):
            return
        time.sleep(30)


def on_switch(on):
    me = account()
    if on or me not in raised:
        return
    if me in scores_of and oncord_api.hooks["connected"]():
        give_back(me)
    else:
        threading.Thread(target=user_action(give_back_later), args=(me,), daemon=True, name="oncord-emoji").start()
