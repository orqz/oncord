# SPDX-License-Identifier: GPL-3.0-or-later

import threading
import time

import chat_rows
from oncord_api import OpenedChannel, define_settings, my_id, who

NAME = "TypingIndicator"
DESCRIPTION = "Shows dots on the channels where someone is typing"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
NATIVE = True
RESTART_NEEDED = False

DOTS, AVATARS = 1, 2


def _rewrite(_value=None):
    write_rows()


SETTINGS = define_settings(
    NAME,
    {
        "includeCurrentChannel": {
            "type": "bool",
            "label": "Include current channel",
            "description": "Includes the channel you have open",
            "default": True,
            "on_change": _rewrite,
        },
        "includeMutedChannels": {
            "type": "bool",
            "label": "Include muted channels",
            "description": "Includes channels you muted",
            "default": False,
            "on_change": _rewrite,
        },
        "includeIgnoredUsers": {
            "type": "bool",
            "label": "Include ignored people",
            "description": "Includes people you ignore",
            "default": False,
            "on_change": _rewrite,
        },
        "includeBlockedUsers": {
            "type": "bool",
            "label": "Include blocked people",
            "description": "Includes people you blocked",
            "default": False,
            "on_change": _rewrite,
        },
        "indicatorMode": {
            "type": "select",
            "label": "Typing list",
            "description": "Chooses what the typing command lists, as channel rows always get dots",
            "default": DOTS | AVATARS,
            "options": [(DOTS | AVATARS, "Who is typing"), (DOTS, "How many are typing")],
            "hidden": True,
        },
    },
)

TYPING_FOR = 10
MAX_ENTRIES = 2000
typing = {}
blocked, ignored = set(), set()
muted_channels, muted_guilds = set(), set()
opened = OpenedChannel(typing=True)

FILE = chat_rows.ChatFile("typing-indicator")
_rows = {"written": None, "timer": None}
_rows_lock = threading.Lock()


def marked(now=None):
    """{channel id: how many are typing}, the filters applied."""
    now = time.time() if now is None else now
    out = {}
    for (cid, uid), (until, _name, gid) in list(typing.items()):
        if until > now and shown(cid, uid, gid):
            out[cid] = out.get(cid, 0) + 1
    return out


def write_rows():
    now = time.time()
    for k, v in list(typing.items()):
        if v[0] <= now:
            typing.pop(k, None)
    rows = marked(now)
    with _rows_lock:
        if rows != _rows["written"]:
            FILE.clear()
            for cid, n in rows.items():
                FILE.set(cid, n)
            FILE.write()
            _rows["written"] = rows
        if _rows["timer"]:
            _rows["timer"].cancel()
            _rows["timer"] = None
        ends = [v[0] for v in list(typing.values()) if v[0] > now]
        if ends:
            t = threading.Timer(min(ends) - now + 0.05, write_rows)
            t.daemon = True
            t.start()
            _rows["timer"] = t


def on_request(req):
    if opened.note(req) and not SETTINGS.store.includeCurrentChannel:
        write_rows()
    return None


def note_relationship(r):
    uid = str(r.get("id") or (r.get("user") or {}).get("id"))
    blocked.discard(uid)
    ignored.discard(uid)
    if r.get("type") == 2:
        blocked.add(uid)
    if r.get("user_ignored"):
        ignored.add(uid)


def note_guild_settings(s):
    gid = s.get("guild_id")
    if gid:
        (muted_guilds.add if s.get("muted") else muted_guilds.discard)(str(gid))
    for o in s.get("channel_overrides") or []:
        if isinstance(o, dict) and o.get("channel_id"):
            (muted_channels.add if o.get("muted") else muted_channels.discard)(str(o["channel_id"]))


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event == "TYPING_START":
        uid = str(data.get("user_id") or "")
        if not uid or uid == my_id() or not data.get("channel_id"):
            return False
        member = data.get("member") or {}
        name = member.get("nick") or who(member.get("user")) if isinstance(member.get("user"), dict) else uid
        key = (str(data["channel_id"]), uid)
        if key in typing or len(typing) < MAX_ENTRIES:
            typing[key] = (time.time() + TYPING_FOR, name, data.get("guild_id"))
            write_rows()
    elif event == "MESSAGE_CREATE":
        if typing.pop((str(data.get("channel_id")), str((data.get("author") or {}).get("id"))), None):
            write_rows()
    elif event == "READY":
        for r in data.get("relationships") or []:
            if isinstance(r, dict):
                note_relationship(r)
        ugs = data.get("user_guild_settings")
        for s in (ugs.get("entries") if isinstance(ugs, dict) else ugs) or []:
            if isinstance(s, dict):
                note_guild_settings(s)
    elif event in ("RELATIONSHIP_ADD", "RELATIONSHIP_UPDATE"):
        note_relationship(data)
    elif event == "RELATIONSHIP_REMOVE":
        blocked.discard(str(data.get("id")))
        ignored.discard(str(data.get("id")))
    elif event == "USER_GUILD_SETTINGS_UPDATE":
        note_guild_settings(data)
    return False


def shown(cid, uid, gid):
    s = SETTINGS.store
    if cid == opened.id and not s.includeCurrentChannel:
        return False
    if not s.includeMutedChannels and (cid in muted_channels or (gid and str(gid) in muted_guilds)):
        return False
    if uid in blocked and not s.includeBlockedUsers:
        return False
    if uid in ignored and not s.includeIgnoredUsers:
        return False
    return True


def on_command(args):
    now = time.time()
    for k in [k for k, v in typing.items() if v[0] <= now]:
        del typing[k]
    by_channel = {}
    for (cid, uid), (_until, name, gid) in typing.items():
        if shown(cid, uid, gid):
            by_channel.setdefault(cid, []).append(name)
    if not by_channel:
        return "No one's typing right now."
    avatars = SETTINGS.store.indicatorMode & AVATARS
    lines = []
    for cid, who_types in by_channel.items():
        if avatars:
            lines.append(f"<#{cid}>: " + ", ".join(who_types) + " typing…")
        else:
            lines.append(f"<#{cid}>: {len(who_types)} typing…")
    return "\n".join(lines)
