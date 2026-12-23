# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows when a member's timeout ends, after their name.
native.c draws "· timed out until 21:30" from native-timeouts.txt, written before Phoenix gets the message.
An end time, not a countdown, because Phoenix builds a row once."""

import datetime
import re

import chat_rows

NAME = "ShowTimeoutDuration"
DESCRIPTION = "Shows when someone's timeout ends, next to their name"
CATEGORY = "Servers & Members"
NATIVE = True
RESTART_NEEDED = False

HISTORY = re.compile(r"^/channels/\d+/messages(?:/pins)?$")
COLOR = "f23f43"  # Discord's danger red, like its timeout icon

FILE = chat_rows.ChatFile("timeouts")
FILE.option("color", COLOR)


def ends(msg):
    """When the author's timeout ends (an aware datetime), or None."""
    member = msg.get("member") if isinstance(msg, dict) else None
    until = member.get("communication_disabled_until") if isinstance(member, dict) else None
    if not isinstance(until, str) or not until:
        return None
    try:
        t = datetime.datetime.fromisoformat(until.replace("Z", "+00:00"))
    except ValueError:
        return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=datetime.UTC)
    return t


def label(msg, now=None):
    t = ends(msg)
    now = now or datetime.datetime.now(datetime.UTC)
    if not t or t <= now:
        return None
    local, today = t.astimezone(), now.astimezone().date()
    clock = f"{local.hour:02d}:{local.minute:02d}"
    if local.date() != today:
        clock = f"{local:%b} {local.day}, {clock}"
    return f"· timed out until {clock}"


def _store(msgs):
    changed = False
    for m in msgs:
        if isinstance(m, dict) and m.get("id"):
            changed |= FILE.set(m["id"], label(m))
    if changed:
        FILE.write()


def on_dispatch(event, data):
    if event in ("MESSAGE_CREATE", "MESSAGE_UPDATE") and isinstance(data, dict):
        _store([data])
    return False


def on_response(req, data):
    if req.method == "GET" and HISTORY.match(req.oncord_path) and isinstance(data, list):
        _store(data)
    return False
