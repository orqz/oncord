# SPDX-License-Identifier: GPL-3.0-or-later
"""Looking up people by id. Plugins import this from oncord_api.

Discord refuses GET /users/{id} to user accounts (403), so find_user() uses what the proxy has seen and asks for
the rest as Phoenix opens a profile: GET /users/{id}/profile.
"""

import collections
import re
import threading

import discord_api

KEEP = 5000  # people remembered, the most recent ones
FIELDS = ("id", "username", "global_name", "discriminator", "avatar", "banner", "bot", "avatar_decoration_data")
ANSWERS = re.compile(
    r"^/users/(\d+|@me)/profile$|^/channels/\d+/messages(/\d+|/pins)?$"
    r"|^/guilds/\d+/members(/\d+|/search)?$|^/users/@me/(relationships|channels)$"
)

_people = collections.OrderedDict()
_lock = threading.Lock()
_me = {}


def _keep(u):
    uid = str(u.get("id") or "")
    if not uid.isdigit() or not u.get("username"):
        return
    rec = {k: u[k] for k in FIELDS if k in u}
    rec["id"] = uid
    with _lock:
        old = _people.pop(uid, {})
        _people[uid] = {**old, **rec}
        while len(_people) > KEEP:
            _people.popitem(last=False)


def learn(node):
    """Remember every user anywhere inside node."""
    stack = [node]
    while stack:
        n = stack.pop()
        if isinstance(n, dict):
            if "username" in n and "id" in n:
                _keep(n)
            stack.extend(v for v in n.values() if isinstance(v, (dict, list)))
        elif isinstance(n, list):
            stack.extend(v for v in n if isinstance(v, (dict, list)))


def on_dispatch(event, d):
    """Called by core/gateway.py for every gateway event."""
    if event == "READY" and isinstance(d, dict) and isinstance(d.get("user"), dict):
        _me.clear()
        _me.update(d["user"])
    learn(d)


def on_answer(path, data):
    """path is without /api/vN."""
    if ANSWERS.match(path or ""):
        learn(data)


def known_user(uid):
    """The user if the proxy has seen them, else None. Never asks Discord."""
    uid = str(uid)
    if _me.get("id") == uid:
        return {k: _me[k] for k in FIELDS if k in _me}
    with _lock:
        rec = _people.get(uid)
        return dict(rec) if rec else None


def fetch_profile(uid, guild_id=None):
    """(status, answer) of GET /users/{uid}/profile."""
    path = f"/users/{uid}/profile" + (f"?guild_id={guild_id}" if guild_id else "")
    status, data = discord_api.api("GET", path)
    if status == 200 and isinstance(data, dict):
        learn(data.get("user"))
    return status, data


def find_user(uid, guild_id=None):
    """(user or None, status, answer). Someone already seen gives (user, 200, None). 403 or 404: Discord
    won't show them to you."""
    rec = known_user(uid)
    if rec:
        return rec, 200, None
    status, data = fetch_profile(uid, guild_id)
    if status == 200 and isinstance(data, dict) and isinstance(data.get("user"), dict):
        return data["user"], status, data
    return None, status, data


def reset():
    with _lock:
        _people.clear()
    _me.clear()
