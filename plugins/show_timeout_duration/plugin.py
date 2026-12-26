# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows when a member's timeout ends, after their name. Loaded messages don't say it, but GUILD_MEMBERS_CHUNK does.
An end time, not a countdown, because Phoenix builds a row once."""

import datetime

import chat_rows
from oncord_api import walk

NAME = "ShowTimeoutDuration"
DESCRIPTION = "Shows when someone's timeout ends, next to their name"
CATEGORY = "Servers & Members"
NATIVE = True
RESTART_NEEDED = False

COLOR = "f23f43"  # Discord's danger red, like its timeout icon

FILE = chat_rows.ChatFile("timeouts")
FILE.option("color", COLOR)
timeouts = {}  # (server id, user id) -> when it ends


def ends(member):
    """An aware datetime, or None."""
    until = member.get("communication_disabled_until")
    if not isinstance(until, str) or not until:
        return None
    try:
        t = datetime.datetime.fromisoformat(until.replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=datetime.UTC)


def label(t, now=None):
    now = now or datetime.datetime.now(datetime.UTC)
    if not t or t <= now:
        return None
    local, today = t.astimezone(), now.astimezone().date()
    clock = f"{local.hour:02d}:{local.minute:02d}"
    if local.date() != today:
        clock = f"{local:%b} {local.day}, {clock}"
    return f"· timed out until {clock}"


def note(guild, user, member):
    """True if this member's timeout changed."""
    if not guild or not user or "communication_disabled_until" not in member:
        return False
    key, t = (str(guild), str(user)), ends(member)
    if t and t <= datetime.datetime.now(datetime.UTC):
        t = None
    if t == timeouts.get(key):
        return False
    if t:
        timeouts[key] = t
    else:
        del timeouts[key]
    return True


def mark(messages):
    with chat_rows.lock:
        if any([FILE.set(m.id, label(timeouts.get((m.guild, m.author)))) for m in list(messages)]):
            FILE.write()


MEMBERS = ("GUILD_MEMBER_UPDATE", "GUILD_MEMBERS_CHUNK", "GUILD_MEMBER_LIST_UPDATE")
EVENTS = chat_rows.EVENTS + MEMBERS


def on_dispatch(event, data):
    message = chat_rows.MODEL.on_dispatch(event, data)
    if not isinstance(data, dict):
        return False
    changed = []
    if event in chat_rows.MESSAGES:
        if isinstance(data.get("member"), dict) and isinstance(data.get("author"), dict):
            changed.append(note(data.get("guild_id"), data["author"].get("id"), data["member"]))
    elif event == "READY":  # you and your friends, whom Phoenix doesn't ask for
        for g, members in zip(data.get("guilds") or [], data.get("merged_members") or [], strict=False):
            changed += [note(g.get("id"), m.get("user_id"), m) for m in members or []]
    elif event in MEMBERS:

        def member(d):
            if isinstance(d.get("user"), dict):
                changed.append(note(data.get("guild_id"), d["user"].get("id"), d))

        walk(data, member)
    if any(changed):
        mark(chat_rows.MODEL.messages.values())
    elif message:
        mark([message])
    return False


def on_response(req, data):
    mark(chat_rows.MODEL.on_response(req, data))
    return False
