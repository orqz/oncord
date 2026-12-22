# SPDX-License-Identifier: GPL-3.0-or-later

import re
import threading
import time

import chat_rows
import oncord_api
import oncord_guilds
from oncord_api import api, my_id

NAME = "ForceOwnerCrown"
DESCRIPTION = "Shows the crown of the server owner even in big servers"
CATEGORY = "Servers & Members"
ENABLED_BY_DEFAULT = False
NATIVE = True
RESTART_NEEDED = False

GUILD = re.compile(r"^/guilds/(\d+)$")
MY_GUILDS = re.compile(r"^/users/@me/guilds$")

NONE = "-"  # asked, and Discord wouldn't show the server: never asked again
WAIT = 6.0
GAP = 6.0
RETRY = 60.0
FILE = chat_rows.ChatFile("owner-crown")
try:  # what an earlier run learnt: owners rarely change
    for _line in FILE.path.read_text(encoding="utf-8").splitlines():
        _g, _, _o = _line.partition("\t")
        if _g.isdigit() and (_o.isdigit() or _o == NONE):
            FILE.set(_g, _o)
except OSError:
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


def unknown():
    return [g for g in oncord_guilds.guild_ids() if g not in FILE.lines]


def ask(gid):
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


lock = threading.Lock()
wake = threading.Event()
Q = {"due": {}, "focus": None, "last": -1e9, "running": False, "queued": False}
clock = time.monotonic


def queue(gids, at):
    with lock:
        for g in gids:
            if g not in FILE.lines:
                Q["due"].setdefault(g, at)
    _run()


def focus(gid):
    gid = str(gid or "")
    if not gid.isdigit() or gid in FILE.lines:
        return
    with lock:
        Q["focus"] = gid
        Q["due"][gid] = min(Q["due"].get(gid, clock()), clock())
    wake.set()
    _run()


def tick(now):
    with lock:
        if now - Q["last"] < GAP:
            return None
        due = {g: t for g, t in Q["due"].items() if t <= now and g not in FILE.lines}
        for g in [g for g in Q["due"] if g in FILE.lines]:
            del Q["due"][g]
        if not due:
            return None
        gid = Q["focus"] if Q["focus"] in due else min(due, key=lambda g: (due[g], g))
        del Q["due"][gid]
        Q["last"] = now
    if not ask(gid):
        with lock:
            Q["due"].setdefault(gid, now + RETRY)
    return gid


def until_next(now):
    with lock:
        if not Q["due"]:
            return None
        return max(Q["last"] + GAP, min(Q["due"].values())) - now


def _worker():
    while True:
        if not oncord_api.hooks["plugin_enabled"](NAME):
            break
        tick(clock())
        wait = until_next(clock())
        if wait is None:
            break
        wake.wait(max(0.05, wait))
        wake.clear()
    with lock:
        Q["running"] = False
    if until_next(clock()) is not None:
        _run()


def _run():
    with lock:
        if Q["running"]:
            return
        Q["running"] = True
    threading.Thread(target=_worker, daemon=True, name="oncord-ownercrown").start()


def on_dispatch(event, data):
    if event == "READY" and isinstance(data, dict):
        note(data.get("guilds") or [])
        Q["queued"] = True
        queue(
            [str(g.get("id")) for g in data.get("guilds") or [] if isinstance(g, dict) and g.get("id")], clock() + WAIT
        )
    elif event in ("GUILD_CREATE", "GUILD_UPDATE"):
        note([data])
    elif event == "GUILD_MEMBER_LIST_UPDATE" and isinstance(data, dict):
        focus(data.get("guild_id"))
    if not Q["queued"] and oncord_guilds.guild_ids():
        Q["queued"] = True
        queue(oncord_guilds.guild_ids(), clock())
    elif Q["queued"] and not Q["running"] and Q["due"]:
        _run()
    return False


def on_response(req, data):
    path = getattr(req, "oncord_path", "") or ""
    if getattr(req, "method", "") != "GET":
        return False
    if GUILD.match(path) and isinstance(data, dict):
        note([data])
    elif MY_GUILDS.match(path) and isinstance(data, list):
        note(data)
    return False
