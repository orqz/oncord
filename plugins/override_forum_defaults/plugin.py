# SPDX-License-Identifier: GPL-3.0-or-later

import json
import re
import threading
import time

import oncord_api
import oncord_guilds
from files import write_atomic
from oncord_api import Lookups, api, data_dir, define_settings, drop_ours, send_event, user_action, walk

NAME = "OverrideForumDefaults"
DESCRIPTION = "Opens forum channels with the layout and order you prefer"
LABEL = "Forum Defaults"
CATEGORY = "Servers & Members"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False


def _changed(_value):
    if oncord_api.hooks["plugin_enabled"](NAME):
        show_all()


SETTINGS = define_settings(
    NAME,
    {
        "defaultLayout": {
            "type": "select",
            "label": "Layout",
            "description": "How posts are laid out",
            "default": 1,
            "options": [(1, "List"), (2, "Gallery")],
            "on_change": _changed,
        },
        "defaultSortOrder": {
            "type": "select",
            "label": "Order",
            "description": "Which posts come first",
            "default": 0,
            "options": [(0, "Recently Active"), (1, "Date Posted")],
            "on_change": _changed,
        },
    },
)

FORUM, MEDIA = 15, 16
PER_MINUTE = 10  # channels asked for by themselves
KNOWN = 20
CHANNEL = re.compile(r"^/channels/(\d+)$")
CHANNELS = re.compile(r"^/guilds/\d+/channels$|^/channels/\d+$")
OPENED = re.compile(r"^/channels/(\d+)/(?:threads/search|post-data)$")  # what Phoenix asks when you open a forum
FILE = data_dir() / "forum-defaults.json"

lock = threading.RLock()
lookups = Lookups(lock, per_minute=PER_MINUTE)
forums = {}  # channel id -> the whole channel as Discord last sent it
asked = set()  # channels asked for since the proxy started
_worker = []


def load():
    try:
        kept = json.loads(FILE.read_text(encoding="utf-8"))
        return {str(cid): dict(values) for cid, values in kept.items()}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}


ours = load()  # channel id -> {field: the value Phoenix has from us, which isn't the real one}


def save():
    with lock:
        text = json.dumps(ours)
    FILE.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(FILE, text)


def wanted(c):
    """The defaults you chose, for this kind of channel ({}: it has none)."""
    if c.get("type") not in (FORUM, MEDIA):
        return {}
    want = {"default_sort_order": SETTINGS.store.defaultSortOrder}
    if c["type"] == FORUM:
        want["default_forum_layout"] = SETTINGS.store.defaultLayout
    return want


def note(c, want):
    """Keep the real channel, and which values Phoenix gets that aren't in it. True if those changed."""
    cid = str(c["id"])
    with lock:
        if "name" in c:  # the whole channel; READY also has pieces
            forums[cid] = dict(c)
        put = {k: v for k, v in want.items() if c.get(k) != v}
        before = ours.get(cid)
        if put:
            ours[cid] = put
        else:
            ours.pop(cid, None)
        return before != (put or None)


def override(c):
    want = wanted(c)
    if not want or "id" not in c:
        return False
    if note(c, want):
        changes.append(c["id"])
    hit = any(c.get(k) != v for k, v in want.items())
    c.update(want)
    return hit


changes = []  # what one event or answer changed in `ours`: saved once at its end


def override_all(data):
    changes.clear()
    hit = walk(data, override)
    if changes:
        save()
    return hit


def show(cid, values):
    """Hand Phoenix the channel with these values ({}: the real ones). A
    CHANNEL_UPDATE is the whole channel, and needs a server and a version newer
    than Phoenix's: without one (Discord's API has none) Phoenix hangs up."""
    with lock:
        c = forums.get(cid)
        gid = c and (c.get("guild_id") or (oncord_guilds.channel(cid) or {}).get("guild_id"))
        if not gid:
            return False
        c["version"] = max(int(time.time() * 1000), int(c.get("version") or 0) + 1)
        note(c, values)
        out = dict(c, guild_id=gid, **values)
    save()
    send_event("CHANNEL_UPDATE", out)
    return True


def show_all():
    for cid, c in list(forums.items()):
        show(cid, wanted(c))


def ask(cid):
    with lock:
        if cid in asked:
            return
        asked.add(cid)
        lookups.add(cid)
        if _worker:
            return
        _worker.append(threading.Thread(target=worker, daemon=True, name="oncord-forumdefaults"))
    _worker[0].start()


def fetch(cid):
    status, c = api("GET", f"/channels/{cid}")
    if status == 200 and isinstance(c, dict):
        if not wanted(c):
            return None
        with lock:
            forums[cid] = dict(c)
        return True
    return None if status in (403, 404) else False


def worker():
    while True:
        look_up(lookups.next())


def look_up(cid):
    got = fetch(cid)
    if got and oncord_api.hooks["plugin_enabled"](NAME):
        show(cid, wanted(forums[cid]))
    elif got is False:
        with lock:
            asked.discard(cid)  # again the next time you open it


def give_back():
    for cid in list(ours):
        while not oncord_api.hooks["connected"]():
            time.sleep(2)  # Phoenix isn't there to be told
        if oncord_api.hooks["plugin_enabled"](NAME):
            return  # on again already
        if show(cid, {}):
            continue
        got = fetch(cid)
        if got:
            show(cid, {})
        elif got is None:  # gone, or not yours to see any more
            with lock:
                ours.pop(cid, None)
            save()
    if not oncord_api.hooks["plugin_enabled"](NAME):
        with lock:
            forums.clear()  # nobody keeps these up to date while it's off


def on_switch(on):
    with lock:
        asked.clear()
    if on:
        show_all()
        known = [c["id"] for c in oncord_guilds.all_channels() if c["type"] in (FORUM, MEDIA)]
        for cid in [cid for cid in known if cid not in forums][:KNOWN]:
            ask(cid)
    else:
        threading.Thread(target=user_action(give_back), daemon=True, name="oncord-forumdefaults-off").start()


def on_request(req):
    m = CHANNEL.match(req.oncord_path)
    if m and req.method == "PATCH":
        drop_ours(req, {k: (v,) for k, v in ours.get(m.group(1), {}).items()})
    m = OPENED.match(req.oncord_path)
    if m:
        ask(m.group(1))


def on_dispatch(event, data):
    if event in ("READY", "GUILD_CREATE", "CHANNEL_CREATE", "CHANNEL_UPDATE") and isinstance(data, dict):
        return override_all(data)
    if event == "CHANNEL_DELETE" and isinstance(data, dict):
        with lock:
            forums.pop(str(data.get("id")), None)
            known = ours.pop(str(data.get("id")), None)
        if known:
            save()
    return False


def on_response(req, data):
    if req.method == "GET" and CHANNELS.match(req.oncord_path):
        return override_all(data)
    return False
