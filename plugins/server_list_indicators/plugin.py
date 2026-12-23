# SPDX-License-Identifier: GPL-3.0-or-later
"""Counts your online friends and servers.
Under the Home button, drawn by native.c. Everything is counted from gateway events."""

import chat_rows
from oncord_api import define_settings

NAME = "ServerListIndicators"
DESCRIPTION = "Shows how many friends are online and how many servers you're in"
CATEGORY = "Servers & Members"
NATIVE = True
RESTART_NEEDED = False

SERVER, FRIEND, BOTH = 1, 2, 3
FILE = chat_rows.ChatFile("server-list-indicators")


def _write(_value=None):
    """The two lines, rewritten only when one changes."""
    changed = [FILE.option(key, text) for key, text in lines().items()]
    if any(changed):
        FILE.write()


SETTINGS = define_settings(
    NAME,
    {
        "mode": {
            "type": "select",
            "label": "Show",
            "description": "Which counts you see",
            "default": FRIEND,
            "on_change": _write,
            "options": [(FRIEND, "Friends online"), (SERVER, "Servers"), (BOTH, "Friends online and servers")],
        },
    },
)

state = {"ready": False}  # READY has come; before that nothing is shown
friends = set()
status = {}  # user id -> status
servers = set()


def presences(rows):
    for p in rows or []:
        if not isinstance(p, dict):
            continue
        uid = p.get("user_id") or (p.get("user") or {}).get("id")
        if uid:
            status[str(uid)] = p.get("status")


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event == "READY":
        state["ready"] = True
        friends.clear()
        friends.update(
            str(r.get("id")) for r in data.get("relationships") or [] if isinstance(r, dict) and r.get("type") == 1
        )
        servers.clear()
        servers.update(str(g["id"]) for g in data.get("guilds") or [] if isinstance(g, dict) and g.get("id"))
        presences((data.get("merged_presences") or {}).get("friends"))
        presences(data.get("presences"))
    elif event == "READY_SUPPLEMENTAL":
        presences((data.get("merged_presences") or {}).get("friends"))
    elif event in ("RELATIONSHIP_ADD", "RELATIONSHIP_UPDATE"):
        (friends.add if data.get("type") == 1 else friends.discard)(str(data.get("id")))
    elif event == "RELATIONSHIP_REMOVE":
        friends.discard(str(data.get("id")))
    elif event == "PRESENCE_UPDATE" and not data.get("guild_id"):
        presences([data])
    elif event == "GUILD_CREATE" and data.get("id"):
        servers.add(str(data["id"]))
    elif event == "GUILD_DELETE" and data.get("id") and not data.get("unavailable"):
        servers.discard(str(data["id"]))
    else:
        return False
    _write()
    return False


def lines():
    """What stands under Home; empty texts aren't shown, nor anything until the counts are known."""
    mode = SETTINGS.store.mode if state["ready"] else 0
    online = sum(1 for f in friends if status.get(f) not in (None, "offline", "invisible"))
    return {
        "friends": f"{online:,} online" if mode & FRIEND else "",
        "servers": f"{len(servers):,} server{'' if len(servers) == 1 else 's'}" if mode & SERVER else "",
    }
