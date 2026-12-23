# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows the owner's crown also where roles would hide it.

native-owner-crown.txt has "server id<TAB>owner id" ("-": Discord wouldn't show it). READY rarely names owners, so the
open server, and only that one, is asked for once when its member list comes. Don't use on_send for that: toggling the
plugin would then resend your presence.
"""

import re
import threading
import time

import chat_rows
import oncord_guilds
import open_channel
from oncord_api import api, my_id

NAME = "ForceOwnerCrown"
DESCRIPTION = "Shows the crown of the server owner even in big servers"
CATEGORY = "Servers & Members"
NATIVE = True
RESTART_NEEDED = False

GUILD = re.compile(r"^/guilds/(\d+)$")
MY_GUILDS = re.compile(r"^/users/@me/guilds$")

NONE = "-"  # asked, and Discord wouldn't show the server: never asked again
RETRY = 60.0  # seconds before a refused or failed ask may be tried again
FILE = chat_rows.ChatFile("owner-crown")
try:  # what an earlier run learnt: owners rarely change
    for _line in FILE.path.read_text(encoding="utf-8").splitlines():
        _g, _, _o = _line.partition("\t")
        if _g.isdigit() and (_o.isdigit() or _o == NONE):
            FILE.set(_g, _o)
except (OSError, ValueError):  # none yet, or damaged
    pass


def _snowflake(v):
    v = str(v or "")
    return v if v.isdigit() and v != "0" else None


def owner_of(guild):
    """(server id, owner id) from a server object in any of Discord's shapes, or None."""
    if not isinstance(guild, dict):
        return None
    if isinstance(guild.get("guild"), dict):  # some events wrap it
        return owner_of(guild["guild"])
    gid = _snowflake(guild.get("id"))
    props = guild.get("properties") if isinstance(guild.get("properties"), dict) else {}
    owner = _snowflake(guild.get("owner_id") or props.get("owner_id"))
    if gid and not owner and guild.get("owner") is True:  # /users/@me/guilds: "owner": true
        owner = _snowflake(my_id())
    return (gid, owner) if gid and owner else None


def note(guilds):
    """Remember the owners of these server objects; True if the file changed."""
    changed = False
    for g in guilds:
        found = owner_of(g)
        if found:
            changed |= FILE.set(*found)
    if changed:
        FILE.write()
    return changed


def ask(gid):
    """Ask Discord who owns the server. False to try again later (offline, rate limit, plugin off)."""
    status, data = api("GET", f"/guilds/{gid}")
    if status == 200 and isinstance(data, dict):
        if not note([data]) and FILE.set(gid, NONE):  # an answer without an owner
            FILE.write()
        return True
    if status in (403, 404):
        if FILE.set(gid, NONE):
            FILE.write()
        return True
    return False


asked = {}  # server id -> when it was asked for last
clock = time.monotonic


def look():
    """Find out who owns the open server, unless that's known or was asked a moment ago."""
    gid = open_channel.server()
    if not gid or gid in FILE.lines:
        return
    owner = (oncord_guilds.guild(gid) or {}).get("owner_id")
    if owner:  # came by while the plugin was off
        note([{"id": gid, "owner_id": owner}])
        return
    if clock() - asked.get(gid, -1e9) < RETRY:
        return
    asked[gid] = clock()
    threading.Thread(target=ask, args=(gid,), daemon=True, name="oncord-ownercrown").start()


def on_dispatch(event, data):
    if event == "READY" and isinstance(data, dict):
        note(data.get("guilds") or [])
    elif event in ("GUILD_CREATE", "GUILD_UPDATE"):
        note([data])
    elif event == "GUILD_MEMBER_LIST_UPDATE":  # also comes for servers you had open before
        look()
    return False


def on_response(req, data):
    path = req.oncord_path
    if req.method != "GET":
        return False
    if GUILD.match(path) and isinstance(data, dict):
        note([data])
    elif MY_GUILDS.match(path) and isinstance(data, list):
        note(data)
    return False
