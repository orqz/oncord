# SPDX-License-Identifier: GPL-3.0-or-later

import threading

import oncord_guilds
from account import me
from oncord_api import api, define_settings, id_number, notify, send_event, server_menu, user_action

NAME = "ReadAllNotifications"
DESCRIPTION = "Clears the unread marks of all your servers"
CATEGORY = "Servers & Members"
ENABLED_BY_DEFAULT = False

SETTINGS = define_settings(
    NAME,
    {
        "includeDMs": {
            "type": "bool",
            "label": "Include DMs",
            "description": "Marks DMs and groups as read too",
            "default": False,
        },
    },
)

THREAD_TYPES = (10, 11, 12)
CATEGORY_CHANNEL = 4

read = {}
kind = {}


def note_thread(t):
    """A thread you're in (archived ones are left alone)."""
    if not isinstance(t, dict) or not t.get("id"):
        return
    if (t.get("thread_metadata") or {}).get("archived"):
        forget(t["id"])
    else:
        kind[t["id"]] = "thread"


def forget(cid):
    for d in (read, kind):
        d.pop(cid, None)


def joined(thread):
    """Is this a thread you're in? (READY's guild threads are only yours.)"""
    mine = me.get("id")
    return bool(thread.get("member")) or (mine is not None and thread.get("owner_id") == mine)


def note_read_states(rs):
    entries = rs.get("entries") if isinstance(rs, dict) else rs
    for e in entries or []:
        if isinstance(e, dict) and e.get("id") and e.get("read_state_type", 0) == 0:
            read[e["id"]] = e.get("last_message_id") or "0"


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event == "READY":
        for guild in data.get("guilds") or []:
            for t in (guild.get("threads") or []) if isinstance(guild, dict) else []:
                note_thread(t)
        for c in data.get("private_channels") or []:
            if isinstance(c, dict) and c.get("id"):
                kind[c["id"]] = "dm"
        note_read_states(data.get("read_state"))
    elif event == "READY_SUPPLEMENTAL":
        note_read_states(data.get("read_state"))
    elif event == "GUILD_CREATE":
        for t in data.get("threads") or []:
            if isinstance(t, dict) and joined(t):
                note_thread(t)
    elif event in ("CHANNEL_DELETE", "THREAD_DELETE") and data.get("id"):
        forget(data["id"])
    elif event in ("THREAD_CREATE", "THREAD_UPDATE"):
        if data.get("id") in kind or joined(data):
            note_thread(data)
    elif event == "THREAD_LIST_SYNC":
        mine = {m.get("id") for m in data.get("members") or [] if isinstance(m, dict)}
        for t in data.get("threads") or []:
            if isinstance(t, dict) and (t.get("id") in mine or joined(t)):
                note_thread(t)
    elif event == "THREAD_MEMBER_UPDATE" and data.get("id"):
        kind.setdefault(data["id"], "thread")
    elif event == "THREAD_MEMBERS_UPDATE" and data.get("id"):
        if me.get("id") in (data.get("removed_member_ids") or []):
            forget(data["id"])
    elif event == "MESSAGE_CREATE" and data.get("channel_id") and data.get("id"):
        c = data["channel_id"]
        if c not in kind and not data.get("guild_id"):
            kind[c] = "dm"
        if (data.get("author") or {}).get("id") == me.get("id"):
            read[c] = data["id"]
    elif event == "MESSAGE_ACK" and data.get("channel_id"):
        read[data["channel_id"]] = data.get("message_id") or "0"
    return False


def kind_of(c):
    if c["type"] == CATEGORY_CHANNEL:
        return None
    if c["type"] in THREAD_TYPES or kind.get(c["id"]) == "thread":
        return "thread" if kind.get(c["id"]) == "thread" and not c["archived"] else None
    if c["guild_id"]:
        return "guild"
    if c["type"] in (1, 3) or kind.get(c["id"]) == "dm":
        return "dm"
    return None


def unread():
    kinds = ("guild", "thread", "dm") if SETTINGS.store.includeDMs else ("guild", "thread")
    return [
        (c["id"], c["last_message_id"])
        for c in oncord_guilds.all_channels()
        if c["last_message_id"]
        and kind_of(c) in kinds
        and id_number(c["last_message_id"]) > id_number(read.get(c["id"], "0"))
    ]


def mark(todo):
    """Tell Discord and Phoenix; returns (channels done, error text or None)."""
    done = 0
    for i in range(0, len(todo), 100):
        batch = todo[i : i + 100]
        status, _ = api(
            "POST",
            "/read-states/ack-bulk",
            {"read_states": [{"channel_id": c, "message_id": m, "read_state_type": 0} for c, m in batch]},
        )
        if not 200 <= status < 300:
            return done, "Discord said no ({}) after {} channels.".format(status or "no answer", done)
        for c, m in batch:
            read[c] = m
            send_event("MESSAGE_ACK", {"channel_id": c, "message_id": m, "version": 0, "mention_count": 0, "flags": 0})
        done += len(batch)
    return done, None


def unseen_servers():
    return [g for g in oncord_guilds.guild_ids() if not (oncord_guilds.guild(g) or {}).get("channels_known")]


def finish(servers):
    for gid in servers:
        oncord_guilds.channels_in(gid, ask=True)
    done, error = mark(unread())
    notify(error or "Done: {} more {} now read.".format(done, "channel" if done == 1 else "channels"))


def plural(n, word):
    return "{} {}{}".format(n, word, "" if n == 1 else "s")


def on_command(args):
    return read_all() if args.strip().lower() in ("now", "all") else None


def read_all():
    todo = unread()
    servers = unseen_servers()
    done, error = mark(todo)
    if error:
        return error
    answer = "Done: {} now read.".format(plural(done, "channel")) if todo else "Nothing unread."
    if servers:
        threading.Thread(target=user_action(finish), args=(servers,), daemon=True, name="oncord-readall").start()
        answer += " Asking Discord for the channels of {} oncord hasn't seen whole…".format(
            plural(len(servers), "server")
        )
    return answer


server_menu(NAME, "all", "Mark All Servers as Read", lambda _gid: read_all())
