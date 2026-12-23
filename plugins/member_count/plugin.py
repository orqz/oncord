# SPDX-License-Identifier: GPL-3.0-or-later
"""Online and all members of a server above its member list and in its icon's tooltip, and who is in voice.

The numbers come from what Discord sends Phoenix anyway: server data, member list updates and voice states. A channel's
own list may leave people out, so its online count is that list's. native.c draws the line and asks for a server (once)
when nothing came by itself. File: native-member-count.txt, see native.c.
"""

import threading

import chat_rows
import oncord_guilds
from oncord_api import api, define_settings, server_menu

NAME = "MemberCount"
DESCRIPTION = "Counts a server's members, in total and online, above the member list"
CATEGORY = "Servers & Members"
HOW = None  # it also shows by itself
NATIVE = True
PARTLY_NATIVE = True
RESTART_NEEDED = False

FILE = chat_rows.ChatFile("member-count")
OWN_LIST = 1 << 63  # a channel's line in the file; its bare id can be its server's


def _write(_value=None):
    with lock:
        write()


SETTINGS = define_settings(
    NAME,
    {
        "memberList": {
            "type": "bool",
            "label": "Member list",
            "description": "Shows the counts above the member list",
            "default": True,
        },
        "toolTip": {
            "type": "bool",
            "label": "Server tooltips",
            "description": "Shows the counts when the mouse is on a server's icon",
            "default": True,
        },
        "voiceActivity": {
            "type": "bool",
            "label": "People in voice",
            "description": "Adds how many people are in voice channels, above the member list",
            "default": True,
            "on_change": _write,
        },
    },
)

lock = threading.RLock()
total = {}  # server id -> members
online = {}  # server id -> members online
lists = {}  # server id -> {list id: online}
list_of = {}  # channel id -> (server id, list id)
opened = {}  # server id -> the channels Phoenix last asked the lists of
waiting = {}  # server id -> a channel whose list has just been asked for
threads = {}  # thread id -> {user id: online}
asked = set()  # servers looked up

OFFLINE = (None, "offline", "invisible")


def num(n):
    return f"{n:,}" if isinstance(n, int) else "?"


def text(n):
    return f"{n:,}" if isinstance(n, int) else "-"


def write():
    """The file, rewritten only when a number changed."""
    changed = False
    voice = oncord_guilds.voice_counts() if SETTINGS.store.voiceActivity else {}
    for gid in set(total) | set(online):
        changed |= FILE.set(gid, " ".join(text(d.get(gid)) for d in (online, total, voice)))
    own = {cid: lists.get(gid, {}).get(lid) for cid, (gid, lid) in list_of.items()}
    own.update((tid, sum(people.values())) for tid, people in threads.items())
    for cid, n in own.items():
        changed |= FILE.set(int(cid) | OWN_LIST, None if n is None else text(n))
    if changed:
        FILE.write()


def forget(gid):
    for d in (total, online, lists, opened, waiting):
        d.pop(gid, None)
    FILE.set(gid, None)
    for cid in [c for c, (g, _l) in list_of.items() if g == gid]:
        del list_of[cid]
        FILE.set(int(cid) | OWN_LIST, None)


def note_total(g):
    if isinstance(g, dict) and g.get("id") and isinstance(g.get("member_count"), int):
        total[str(g["id"])] = g["member_count"]


def note_list(d):
    """A member list's update: its groups with their sizes, and the server's own counts."""
    gid, lid = str(d.get("guild_id")), str(d.get("id"))
    if isinstance(d.get("member_count"), int):
        total[gid] = d["member_count"]
    if isinstance(d.get("online_count"), int):
        online[gid] = d["online_count"]
    groups = d.get("groups")
    if isinstance(groups, list):
        lists.setdefault(gid, {})[lid] = sum(
            g.get("count") or 0 for g in groups if isinstance(g, dict) and g.get("id") != "offline"
        )
    # A whole list comes only as the answer to being asked for one
    if any(isinstance(op, dict) and op.get("op") == "SYNC" for op in d.get("ops") or []) and gid in waiting:
        list_of[waiting.pop(gid)] = (gid, lid)


def is_online(m):
    return (m.get("presence") or {}).get("status") not in OFFLINE


def note_thread(d):
    """THREAD_MEMBER_LIST_UPDATE has everyone in an open thread, THREAD_MEMBERS_UPDATE who came and left."""
    tid = str(d.get("thread_id") or d.get("id"))
    if "thread_id" in d:
        threads[tid] = {}
    if tid not in threads:
        return
    for m in (d.get("members") or []) + (d.get("added_members") or []):
        if isinstance(m, dict) and m.get("user_id"):
            threads[tid][str(m["user_id"])] = is_online(m)
    for uid in d.get("removed_member_ids") or []:
        threads[tid].pop(str(uid), None)


def on_send(op, d):
    """Op 37 names the channels whose member lists Phoenix wants."""
    servers = d.get("subscriptions") if op == 37 and isinstance(d, dict) else None
    if not isinstance(servers, dict):
        return False
    with lock:
        for gid, what in servers.items():
            channels = what.get("channels") if isinstance(what, dict) else None
            if isinstance(channels, dict):
                new = [c for c in channels if c not in opened.get(gid, ())]
                opened[gid] = set(channels)
                if len(new) == 1:
                    waiting[gid] = new[0]
                elif new:
                    waiting.pop(gid, None)
    return False


def on_dispatch(event, data):
    if event not in (
        "READY",
        "GUILD_CREATE",
        "GUILD_DELETE",
        "GUILD_MEMBER_LIST_UPDATE",
        "THREAD_MEMBER_LIST_UPDATE",
        "THREAD_MEMBERS_UPDATE",
        "PRESENCE_UPDATE",
        "READY_SUPPLEMENTAL",
        "VOICE_STATE_UPDATE",
        "PASSIVE_UPDATE_V1",
        "PASSIVE_UPDATE_V2",
    ) or not isinstance(data, dict):
        return False
    with lock:
        if event == "READY":
            opened.clear()
            waiting.clear()
            threads.clear()
            for g in data.get("guilds") or []:
                note_total(g)
        elif event == "GUILD_CREATE":
            note_total(data)
        elif event == "GUILD_DELETE":
            if data.get("id") and not data.get("unavailable"):
                forget(str(data["id"]))
                FILE.write()
        elif event == "GUILD_MEMBER_LIST_UPDATE":
            note_list(data)
        elif event in ("THREAD_MEMBER_LIST_UPDATE", "THREAD_MEMBERS_UPDATE"):
            note_thread(data)
        elif event == "PRESENCE_UPDATE":
            uid = str((data.get("user") or {}).get("id") or data.get("user_id"))
            mine = [people for people in threads.values() if uid in people]
            if not mine:
                return False
            for people in mine:
                people[uid] = data.get("status") not in OFFLINE
        write()
    return False


def look_up(gid):
    """A server's counts from Discord: (status, server)."""
    status, g = api("GET", f"/guilds/{gid}?with_counts=true")
    if status == 200 and isinstance(g, dict):
        with lock:
            for d, key in ((total, "approximate_member_count"), (online, "approximate_presence_count")):
                if isinstance(g.get(key), int):
                    d[gid] = g[key]
            write()
    return status, g


def on_command(args):
    """ "count <server id>": native.c shows an open server that Discord sent no numbers for."""
    gid = args.removeprefix("count ")
    if not gid.isdigit() or gid in total or gid in asked:
        return
    asked.add(gid)
    threading.Thread(target=look_up, args=(gid,), daemon=True, name="oncord-count").start()


def count(gid):
    status, g = look_up(gid)
    if status != 200 or not isinstance(g, dict):
        return "Couldn't read the server ({}).".format(status or "no answer")
    return "{}: {} online, {} members".format(
        g.get("name"),
        num(g.get("approximate_presence_count")),
        num(g.get("approximate_member_count")),
    )


server_menu(NAME, "count", "Count Members", count)
