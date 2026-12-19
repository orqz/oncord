import math
import shutil
import subprocess
import unicodedata

from oncord_api import define_settings, my_id, notify, users_in, walk

NAME = "VcNarrator"
DESCRIPTION = "Announces when users join, leave, or move voice channels via narrator"
ENABLED_BY_DEFAULT = False
SPEAKERS = ("spd-say", "espeak-ng", "espeak")
STAGE = 13

SETTINGS = define_settings(NAME, {
    "voice": {"type": "string", "label": "Voice",
              "description": "Narrator voice (empty: the speech program's default voice)", "default": ""},
    "volume": {"type": "number", "label": "Volume", "description": "Narrator Volume", "default": 1},
    "rate": {"type": "number", "label": "Rate", "description": "Narrator Speed", "default": 1},
    "sayOwnName": {"type": "bool", "label": "Say own name", "description": "Say own name", "default": False},
    "latinOnly": {"type": "bool", "label": "Latin only",
                  "description": "Strip non latin characters from names before saying them", "default": False},
    "joinMessage": {"type": "string", "label": "Join message", "description": "Join Message",
                    "default": "{{USER}} joined"},
    "leaveMessage": {"type": "string", "label": "Leave message", "description": "Leave Message",
                     "default": "{{USER}} left"},
    "moveMessage": {"type": "string", "label": "Move message", "description": "Move Message",
                    "default": "{{USER}} moved to {{CHANNEL}}"},
    "muteMessage": {"type": "string", "label": "Mute message", "description": "Mute Message (only self for now)",
                    "default": "{{USER}} muted"},
    "unmuteMessage": {"type": "string", "label": "Unmute message",
                      "description": "Unmute Message (only self for now)", "default": "{{USER}} unmuted"},
    "deafenMessage": {"type": "string", "label": "Deafen message",
                      "description": "Deafen Message (only self for now)", "default": "{{USER}} deafened"},
    "undeafenMessage": {"type": "string", "label": "Undeafen message",
                        "description": "Undeafen Message (only self for now)", "default": "{{USER}} undeafened"},
})

where = {}
users = {}        # user id -> {"username", "global_name"}
nicks = {}        # (guild id, user id) -> nickname
channels = {}     # channel id -> {"name", "type"}
me = {"session": None, "last_channel": None, "mute": None, "deaf": None}
_warned = False


def remember_user(user):
    if isinstance(user, dict) and user.get("id") and "username" in user:
        users[user["id"]] = {"username": user.get("username") or "", "global_name": user.get("global_name")}


def remember_member(guild_id, member):
    if not isinstance(member, dict) or not isinstance(member.get("user"), dict):
        return
    remember_user(member["user"])
    if guild_id:
        nicks[(guild_id, member["user"]["id"])] = member.get("nick")


def remember_channel(c):
    if isinstance(c, dict) and c.get("id") and ("name" in c or "type" in c):
        channels[c["id"]] = {"name": c.get("name") or channels.get(c["id"], {}).get("name") or "",
                             "type": c.get("type", channels.get(c["id"], {}).get("type"))}


def learn(data):
    for u in users_in(data):
        remember_user(u)

    def each(d):
        gid = d.get("id") if "members" in d or "voice_states" in d else None
        for m in d.get("members") or []:
            remember_member(gid or (m.get("guild_id") if isinstance(m, dict) else None), m)
        for c in (d.get("channels") or []) + (d.get("threads") or []):
            remember_channel(c)
        if "session_id" in d and d.get("user_id") and "channel_id" in d:
            where[d["user_id"]] = d["channel_id"]
            if d["user_id"] == my_id() and d.get("session_id") == me["session"]:
                me["last_channel"] = d["channel_id"]
    walk(data, each)


def clean(text):
    latin = SETTINGS.store.latinOnly
    out = []
    for ch in unicodedata.normalize("NFKC", text):
        cat = unicodedata.category(ch)
        if cat[0] in "NP" or ch.isspace():
            out.append(ch)
        elif cat[0] == "L" and (not latin or "LATIN" in unicodedata.name(ch, "")):
            out.append(ch)
    s = "".join(out)
    while "__" in s:
        s = s.replace("__", "_")
    return s.strip()


def format_text(template, user, channel, display_name, nickname):
    return (template
            .replace("{{USER}}", clean(user) or ("Someone" if user else ""))
            .replace("{{CHANNEL}}", clean(channel) or "channel")
            .replace("{{DISPLAY_NAME}}", clean(display_name) or ("Someone" if display_name else ""))
            .replace("{{NICKNAME}}", clean(nickname) or ("Someone" if nickname else "")))


def command(text, program=None):
    program = program or next((p for p in SPEAKERS if shutil.which(p)), None)
    if program is None:
        return None
    s = SETTINGS.store
    volume = min(max(float(s.volume), 0.0), 1.0)
    rate = min(max(float(s.rate), 0.1), 10.0)
    if program == "spd-say":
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

def event_type(uid, channel_id, old_channel_id, is_me):
    if is_me and channel_id != me["last_channel"]:
        old_channel_id = me["last_channel"]
        me["last_channel"] = channel_id
    if channel_id != old_channel_id:
        if channel_id:
            return ("move" if old_channel_id else "join"), channel_id
        if old_channel_id:
            return "leave", old_channel_id
    return "", ""


def voice_state(data):
    uid, new = data.get("user_id"), data.get("channel_id")
    if not uid:
        return
    guild_id = data.get("guild_id")
    if isinstance(data.get("member"), dict):
        remember_member(guild_id, data["member"])
    old = where.get(uid)
    where[uid] = new
    myself = my_id()
    is_me = uid == myself
    if is_me and me["session"] is not None and data.get("session_id") != me["session"]:
        where[uid] = old
        return
    if is_me:
        me["mute"], me["deaf"] = bool(data.get("self_mute")), bool(data.get("self_deaf"))
    my_chan = new if is_me else where.get(myself)
    if channels.get(my_chan, {}).get("type") == STAGE:
        if is_me:
            me["last_channel"] = new
        return
    if not is_me:
        if not my_chan or (new != my_chan and old != my_chan):
            return
    kind, cid = event_type(uid, new, old, is_me)
    if not kind:
        return
    s = SETTINGS.store
    u = users.get(uid, {})
    user = "" if is_me and not s.sayOwnName else (u.get("username") or "")
    display = user and (u.get("global_name") or u.get("username") or "")
    nick = user and (nicks.get((guild_id, uid)) or display)
    say(format_text(SETTINGS.get(kind + "Message"), user, channels.get(cid, {}).get("name", ""), display, nick))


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
    if cid != where.get(my_id()) or old_mute is None or channels.get(cid, {}).get("type") == STAGE:
        return False               # joining/moving, not a toggle
    if deaf != bool(old_deaf):
        kind = "deafen" if deaf else "undeafen"
    elif mute != bool(old_mute):
        kind = "mute" if mute else "unmute"
    else:
        return False
    say(format_text(SETTINGS.get(kind + "Message"), "", channels.get(cid, {}).get("name", ""), "", ""))
    return False
