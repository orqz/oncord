# SPDX-License-Identifier: GPL-3.0-or-later
"""Marks who is in voice in the member list, shows the channel in their full profile, and adds "Find Voice Channel" to
their menu. native.list.c draws the marks from native-voice-marks.txt ("user id<TAB>on", "muted" or "deaf"). The small
profile has Phoenix's own card for that.
Phoenix's READY is partial, so for some servers nobody is seen in voice until someone joins or leaves.
That's why the answer says "that oncord has seen"."""

import threading
import time

import chat_rows
import oncord_guilds
import profile_lines
from oncord_api import CDN, define_settings, known_user, user_menu, users_in

NAME = "UserVoiceShow"
DESCRIPTION = "Shows who is in voice, and in which channel"
CATEGORY = "Voice"
NATIVE = True
PARTLY_NATIVE = True
HOW = None
RESTART_NEEDED = False

sections = profile_lines.Sections("voice")
watched = {}  # user id -> True: whose profile was opened

MARKS = chat_rows.ChatFile("voice-marks")
EVERY = 0.25  # seconds between two writes: a big server has many voice events


def _marks(_value):
    write_marks()


SETTINGS = define_settings(
    NAME,
    {
        "memberList": {
            "type": "bool",
            "label": "Member list",
            "description": "Marks people who are in voice",
            "default": True,
            "on_change": _marks,
        },
    },
)

marks_lock = threading.Lock()
marks = {"was": None, "at": 0.0, "timer": None}


def write_marks():
    """Write the file if it changes: now, or once a write is allowed again."""
    with marks_lock:
        wait = marks["at"] + EVERY - time.monotonic()
        if wait > 0:
            if marks["timer"] is None:
                marks["timer"] = threading.Timer(wait, _late)
                marks["timer"].daemon = True
                marks["timer"].start()
            return
        now = oncord_guilds.voice_marks() if SETTINGS.store.memberList else {}
        if now == marks["was"]:
            return
        marks.update(was=now, at=time.monotonic())
        MARKS.clear()
        for uid, kind in now.items():
            MARKS.set(uid, kind)
        MARKS.write()


def _late():
    with marks_lock:
        marks["timer"] = None
    write_marks()


VOICE_EVENTS = {
    "READY", "READY_SUPPLEMENTAL", "GUILD_CREATE", "GUILD_DELETE", "VOICE_STATE_UPDATE", "PASSIVE_UPDATE_V1",
    "PASSIVE_UPDATE_V2", "CALL_CREATE", "CALL_UPDATE", "CALL_DELETE",
}  # fmt: skip
users = {}  # user id -> {"username", "global_name"}


def remember_users(data):
    for u in users_in(data):
        users[str(u["id"])] = {"username": u.get("username") or "", "global_name": u.get("global_name")}


def icon(gid):
    picture = (oncord_guilds.guild(gid) or {}).get("icon")
    return f"{CDN}/icons/{gid}/{picture}.webp?size=100&quality=lossless" if picture else ""


def show(uid):
    """Write the profile's section from what the gateway sent."""
    place = oncord_guilds.voice_of(uid)
    rows = []
    if place:
        server, cid = place
        if server is None:
            rows = [profile_lines.item("In a call", second="Direct Messages")]
        else:
            channel = oncord_guilds.channel_name(cid)
            rows = [
                profile_lines.item(
                    channel or "A voice channel",
                    picture=icon(server),
                    second=oncord_guilds.guild_name(server) or "",
                )
            ]
    sections.set(uid, None, profile_lines.ROWS, "In Voice", rows)


def on_response(req, data):
    opened = profile_lines.opened(req, data)
    if opened:
        watched[opened[0]] = True
        while len(watched) > profile_lines.KEEP:
            watched.pop(next(iter(watched)))
        show(opened[0])
    return False


def on_dispatch(event, data):
    if event in ("READY", "READY_SUPPLEMENTAL", "GUILD_CREATE", "VOICE_STATE_UPDATE") and isinstance(data, dict):
        remember_users(data)
        for uid in list(watched):
            if event != "VOICE_STATE_UPDATE" or uid == str(data.get("user_id")):
                show(uid)
    if event in VOICE_EVENTS:
        write_marks()
    return False


def on_command(args):
    """ "marks", from native.list.c: just switched on"""
    if args == "marks":
        write_marks()


def menu_voice(uid, gid):
    """Where they are in voice, in one line."""
    person = users.get(uid) or known_user(uid) or {}
    name = person.get("global_name") or person.get("username") or "That person"
    place = oncord_guilds.voice_of(uid)
    if place is None:
        return f"{name} isn't in a voice channel that oncord has seen."
    server, cid = place
    if server is None:
        return f"{name} is in a call in a DM or group."
    return "{} is in {} on {}.".format(
        name,
        oncord_guilds.channel_name(cid, ask=True) or "a voice channel",
        oncord_guilds.guild_name(server, ask=True) or "a server",
    )


write_marks()
user_menu(NAME, "find", "Find Voice Channel", menu_voice)
