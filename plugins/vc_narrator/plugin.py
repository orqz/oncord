# SPDX-License-Identifier: GPL-3.0-or-later

import math
import re
import shutil
import subprocess
import threading
import unicodedata

import oncord_guilds
from oncord_api import define_settings, my_id, notify, users_in, walk

NAME = "VcNarrator"
DESCRIPTION = "Reads out who joins, leaves or moves in your voice channel"
LABEL = "Voice Narrator"
CATEGORY = "Voice"
ENABLED_BY_DEFAULT = False
SPEAKERS = ("spd-say", "espeak-ng", "espeak")
STAGE = 13

SETTINGS = define_settings(
    NAME,
    {
        "voice": {
            "type": "string",
            "label": "Voice",
            "description": "The name of the voice, or nothing for the usual one",
            "default": "",
        },
        "volume": {
            "type": "number",
            "label": "Volume",
            "description": "How loud the voice is, from 0 to 1",
            "default": 1,
        },
        "rate": {
            "type": "number",
            "label": "Speed",
            "description": "How fast the voice speaks, where 1 is normal",
            "default": 1,
        },
        "sayOwnName": {
            "type": "bool",
            "label": "Say my name",
            "description": "Says your name when you join, leave or move",
            "default": False,
        },
        "latinOnly": {
            "type": "bool",
            "label": "Latin letters only",
            "description": "Leaves out letters that the voice may not know",
            "default": False,
        },
        "joinMessage": {
            "type": "string",
            "label": "Join message",
            "description": "What is said when someone joins",
            "default": "{{USER}} came in",
        },
        "leaveMessage": {
            "type": "string",
            "label": "Leave message",
            "description": "What is said when someone leaves",
            "default": "{{USER}} dropped out",
        },
        "moveMessage": {
            "type": "string",
            "label": "Move message",
            "description": "What is said when someone changes channel",
            "default": "{{USER}} switched to {{CHANNEL}}",
        },
        "muteMessage": {
            "type": "string",
            "label": "Mute message",
            "description": "What is said when you mute yourself",
            "default": "Microphone off",
        },
        "unmuteMessage": {
            "type": "string",
            "label": "Unmute message",
            "description": "What is said when you unmute yourself",
            "default": "Microphone on",
        },
        "deafenMessage": {
            "type": "string",
            "label": "Deafen message",
            "description": "What is said when you deafen yourself",
            "default": "Sound off",
        },
        "undeafenMessage": {
            "type": "string",
            "label": "Undeafen message",
            "description": "What is said when you undeafen yourself",
            "default": "Sound on",
        },
    },
)

where = {}  # user id -> voice channel id, for everyone but you
users = {}  # user id -> {"username", "global_name"}
nicks = {}  # (guild id, user id) -> nickname
channels = {}  # channel id -> {"name", "type"}
# this Phoenix session; your phone is another one
me = {"session": None, "channel": None, "mute": None, "deaf": None}
_warned = False


def remember_user(user):
    if isinstance(user, dict) and user.get("id") and "username" in user:
        users[user["id"]] = {"username": user.get("username") or "", "global_name": user.get("global_name")}


def remember_member(guild_id, member):
    if not isinstance(member, dict) or not isinstance(member.get("user"), dict):
        return
    remember_user(member["user"])
    if guild_id and member["user"].get("id"):
        nicks[(guild_id, member["user"]["id"])] = member.get("nick")


def remember_channel(c):
    if isinstance(c, dict) and c.get("id") and ("name" in c or "type" in c):
        channels[c["id"]] = {
            "name": c.get("name") or channels.get(c["id"], {}).get("name") or "",
            "type": c.get("type", channels.get(c["id"], {}).get("type")),
        }


def channel(cid):
    """{"name", "type"}, both None when not known: READY only has the channels
    that changed since Phoenix's own copy."""
    return channels.get(cid) or oncord_guilds.channel(cid) or {"name": None, "type": None}


def ask_channel(cid, then=None):

    def run():
        oncord_guilds.channel(cid, ask=True)
        if then:
            then()

    threading.Thread(target=run, daemon=True, name="oncord-vcnarrator").start()


def announce(kind, cid, names):
    template = SETTINGS.get(kind + "Message")

    def go():
        say(fill(template, names, channel(cid)["name"]))

    if "{{CHANNEL}}" in template and not channel(cid)["name"]:
        ask_channel(cid, go)
    else:
        go()


def learn(data):
    for u in users_in(data):
        remember_user(u)

    def each(d):
        gid = d.get("id") if "members" in d or "voice_states" in d else None
        for key in ("members", "channels", "threads"):
            for x in d[key] if isinstance(d.get(key), list) else []:
                if key != "members":
                    remember_channel(x)
                elif isinstance(x, dict):
                    remember_member(gid or x.get("guild_id"), x)
        if "session_id" in d and isinstance(d.get("user_id"), str) and "channel_id" in d:
            if d["user_id"] != my_id():
                where[d["user_id"]] = d["channel_id"]
            elif d["session_id"] == me["session"]:
                me["channel"] = d["channel_id"]

    walk(data, each)


def readable(ch):
    """Can the voice read this letter or digit?"""
    if ch.isalpha() and SETTINGS.store.latinOnly:
        return ch < "\u0250" or "\u1e00" <= ch < "\u1f00"  # the Latin blocks of Unicode
    return ch.isalnum()


def speakable(name):
    """The words of a name, one space apart. Emoji, underscores and decoration only separate words: a voice would
    spell them out."""
    out = " "
    for ch in unicodedata.normalize("NFKC", name or ""):
        # accents, vowel signs and apostrophes belong to the letter before them
        joins = ch in "'\u2019" or unicodedata.category(ch) in ("Mn", "Mc")
        out += ch if readable(ch) or (joins and out[-1] != " ") else " "
    return " ".join(out.split())


def fill(template, names, channel_name):
    """The sentence to say. names: {placeholder: [names to try, the best first]}, empty to name nobody."""

    def word(m):
        key = m[1]
        if key == "CHANNEL":
            return speakable(channel_name) or "another channel"
        if key not in ("USER", "DISPLAY_NAME", "NICKNAME"):
            return m[0]
        if not names:
            return ""
        return next(filter(None, map(speakable, names[key])), "somebody")

    return " ".join(re.sub(r"\{\{(\w+)\}\}", word, template).split())


def command(text, program=None):
    program = program or next((p for p in SPEAKERS if shutil.which(p)), None)
    if program is None:
        return None
    s = SETTINGS.store
    volume = min(max(float(s.volume), 0.0), 1.0)
    rate = min(max(float(s.rate), 0.1), 10.0)
    if program == "spd-say":
        # our rate is 0.1..10 (1 = normal), spd-say's is -100..100 (0 = normal): a log scale
        argv = ["spd-say", "-r", str(round(100 * math.log10(rate))), "-i", str(round(200 * volume - 100))]
        if s.voice:
            argv += ["-y", s.voice]
        return argv + ["--", text]
    argv = [program, "-s", str(min(max(round(175 * rate), 80), 450)), "-a", str(round(100 * volume))]
    if s.voice:
        argv += ["-v", s.voice]
    return argv + ["--", text]


def say(text):
    global _warned
    if not text:
        return False
    argv = command(text)
    if argv is None:
        if not _warned:
            _warned = True
            notify("VcNarrator needs a speech program: install `espeak-ng` (or speech-dispatcher).")
        return False
    subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return True


# ---------------------------------------------------------------- events


MOVEMENTS = {(False, True): "join", (True, False): "leave", (True, True): "move"}  # (was in a channel, is in one)


def names_of(uid, guild_id):
    u = users.get(uid, {})
    user, shown = u.get("username"), u.get("global_name")
    nick = nicks.get((guild_id, uid))
    return {"USER": [user, shown], "DISPLAY_NAME": [shown, user], "NICKNAME": [nick, shown, user]}


def moved(before, after, names):
    """Someone went from one channel to another; None is no channel."""
    if before != after and channel(me["channel"])["type"] != STAGE:
        announce(MOVEMENTS[bool(before), bool(after)], after or before, names)


def i_moved(data):
    if me["session"] not in (None, data.get("session_id")):
        return
    me["mute"], me["deaf"] = bool(data.get("self_mute")), bool(data.get("self_deaf"))
    before, after = me["channel"], data.get("channel_id")
    me["channel"] = after
    if after and channel(after)["type"] is None:
        ask_channel(after)  # is it a stage?
    moved(before, after, names_of(data["user_id"], data.get("guild_id")) if SETTINGS.store.sayOwnName else {})


def they_moved(data):
    uid, after = data["user_id"], data.get("channel_id")
    before = where.pop(uid, None)
    if after:
        where[uid] = after
    if me["channel"] and me["channel"] in (before, after):
        moved(before, after, names_of(uid, data.get("guild_id")))


def voice_state(data):
    if not isinstance(data.get("user_id"), str):
        return
    remember_member(data.get("guild_id"), data.get("member"))
    if data["user_id"] == my_id():
        i_moved(data)
    else:
        they_moved(data)


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event == "READY":
        me["session"] = data.get("session_id") or me["session"]
    if event in ("READY", "READY_SUPPLEMENTAL", "GUILD_CREATE"):
        learn(data)
    elif event in ("CHANNEL_CREATE", "CHANNEL_UPDATE", "THREAD_CREATE", "THREAD_UPDATE"):
        remember_channel(data)
    elif event in ("GUILD_MEMBER_ADD", "GUILD_MEMBER_UPDATE"):
        remember_member(data.get("guild_id"), data)
    elif event == "VOICE_STATE_UPDATE":
        voice_state(data)
    return False


def on_send(op, d):
    """Phoenix's own voice state update (op 4): you muted/deafened yourself."""
    if op != 4 or not isinstance(d, dict) or not d.get("channel_id"):
        return False
    cid = d["channel_id"]
    mute, deaf = bool(d.get("self_mute")), bool(d.get("self_deaf"))
    old_mute, old_deaf = me["mute"], me["deaf"]
    me["mute"], me["deaf"] = mute, deaf
    if cid != me["channel"] or old_mute is None or channel(cid)["type"] == STAGE:
        return False  # joining/moving, not a toggle
    if deaf != bool(old_deaf):
        kind = "deafen" if deaf else "undeafen"
    elif mute != bool(old_mute):
        kind = "mute" if mute else "unmute"
    else:
        return False
    announce(kind, cid, {})
    return False
