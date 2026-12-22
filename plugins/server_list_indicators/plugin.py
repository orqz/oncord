# SPDX-License-Identifier: GPL-3.0-or-later

import chat_rows
from oncord_api import api, define_settings, guild_names

NAME = "ServerListIndicators"
DESCRIPTION = "Shows how many friends are online and how many servers you're in"
CATEGORY = "Servers & Members"
ENABLED_BY_DEFAULT = False
NATIVE = True
RESTART_NEEDED = False

SERVER, FRIEND, BOTH = 1, 2, 3
FILE = chat_rows.ChatFile("server-list-indicators")


def _write(_value=None):
    """The panel's line, rewritten only when it changes."""
    if FILE.option("text", line()):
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

state = {"ready": False}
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


def catch_up():
    if state["ready"]:
        return
    st, rel = api("GET", "/users/@me/relationships")
    if st == 200 and isinstance(rel, list):
        friends.update(str(r.get("id")) for r in rel if isinstance(r, dict) and r.get("type") == 1)
    servers.update(guild_names())
    state["ready"] = True


def counts():
    mode = SETTINGS.store.mode
    lines = []
    if mode & FRIEND:
        online = sum(1 for f in friends if status.get(f) not in (None, "offline", "invisible"))
        lines.append(f"{online} online")
    if mode & SERVER:
        lines.append(f"{len(servers)} servers")
    return lines


def line():
    """The panel's line (empty until the counts are known)."""
    return " · ".join(counts()) if state["ready"] else ""


def on_command(args):
    catch_up()
    _write()
    return "\n".join(counts())
