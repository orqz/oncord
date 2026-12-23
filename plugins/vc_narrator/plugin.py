# SPDX-License-Identifier: GPL-3.0-or-later
"""Says aloud who joins, leaves or moves in your voice channel, and when you mute or deafen yourself.

Other people pick the names that are said, so a sentence is never part of a command: PowerShell finds it in a variable,
`say` and espeak read it from stdin, and spd-say gets it as one argument after `--`.

Leaving the channel or switching the plugin off ends what is being said, except in speech-dispatcher: its stop command
would silence screen readers too.
"""

import collections
import json
import locale
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import typing
import unicodedata

import oncord_guilds
import plugin_loader  # still loading plugins at this point: use it only inside functions
from logs import log, what
from oncord_api import config, define_settings, my_id, notify, save_config, users_in, walk

NAME = "VcNarrator"
DESCRIPTION = "Reads out who joins, leaves or moves in your voice channel"
LABEL = "Voice Narrator"
CATEGORY = "Voice"
DOCS_NOTE = "On Linux it needs spd-say or the free program espeak-ng"
SPEAKERS = ("spd-say", "espeak-ng", "espeak")
ESPEAK = SPEAKERS[1:]
# where installers put them without telling PATH
PLACES = {
    "nt": (r"C:\Program Files\eSpeak NG", r"C:\Program Files (x86)\eSpeak NG"),
    "posix": ("/opt/homebrew/bin", "/usr/local/bin"),
}
STAGE = 13
MOST_WAITING = 3  # sentences
LONGEST = 20  # seconds for one sentence; a speech program that hangs is ended

# The line is JSON in $env:ONCORD_LINE. Speak() reads it as plain text, never as SSML. No double quotes in
# here: they would need escaping on a command line.
WINDOWS_SCRIPT = """
$ErrorActionPreference = 'Stop'
$line = $env:ONCORD_LINE | ConvertFrom-Json
Add-Type -AssemblyName System.Speech
$speech = New-Object System.Speech.Synthesis.SpeechSynthesizer
if ($line.voice) { try { $speech.SelectVoice($line.voice) } catch { } }
$speech.Volume = $line.volume
$speech.Rate = $line.rate
$speech.Speak([string]$line.text)
"""
# Its voices, one a line: name, tab, language
WINDOWS_VOICES = """
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName System.Speech
$speech = New-Object System.Speech.Synthesis.SpeechSynthesizer
foreach ($v in $speech.GetInstalledVoices()) {
    if ($v.Enabled) { $v.VoiceInfo.Name + [char]9 + $v.VoiceInfo.Culture.Name }
}
"""
LIST_TIME = 6  # seconds for a speech program to say which voices it has
VOICES_SHOWN = 9
MORE = "\u2026"  # the button that shows other voices; no voice has this name


class Line(typing.NamedTuple):
    argv: list
    stdin: str = ""
    env: dict = {}


def built_in():
    """The speech program that comes with Windows or macOS, or None."""
    if sys.platform == "win32":
        root = os.environ.get("SystemRoot", r"C:\Windows")
        path = os.path.join(root, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    elif sys.platform == "darwin":
        path = "/usr/bin/say"
    else:
        return None
    return path if os.path.isfile(path) else None


def speaker(espeak=False):
    """The speech program to use, or None. espeak: rather that one, if it's installed."""
    own = built_in()
    if own and not espeak:
        return own
    for name in ESPEAK + SPEAKERS[:1] if espeak else SPEAKERS:
        found = shutil.which(name) or shutil.which(name, path=os.pathsep.join(PLACES.get(os.name, ())))
        if found:
            return found
    return own


found = {"voices": None, "page": 0}  # what the speech program has, once you asked: [(name, label)]


def read_voices(kind, text):
    """[(what the program calls the voice, its label, its language)] from what it wrote."""
    out = {}
    for line in text.splitlines():
        if kind == "powershell":
            name, _, lang = line.strip().partition("\t")
            label = name
        elif kind == "say":  # Alex                en_US    # Most people recognize me by my voice.
            m = re.match(r"(.+?)\s+([a-z]{2,3}(?:[_-]\w+)*)\s+#", line)
            name, lang = m.groups() if m else ("", "")
            label = name
        elif kind == "spd-say":  # NAME, LANGUAGE and VARIANT, the name with single spaces
            m = re.match(r"\s*(\S+(?: \S+)*)\s{2,}(\S+)\s+\S+\s*$", line)
            name, lang = m.groups() if m else ("", "")
            label = name
            if name == "NAME" or "+" in name:  # the head, and each voice again in every variant
                continue
        else:  # Pty Language Age/Gender VoiceName File; -v takes the language
            m = re.match(r"\s*\d+\s+(\S+)\s+\S+\s+(\S+)", line)
            name = lang = m[1] if m else ""
            label = m[2].replace("_", " ") if m else ""
        if name and not re.search(r"[|=\x00-\x1f]", name + label):  # signs of the list for the page
            out.setdefault(name, (name, label, lang.replace("_", "-")))
    return list(out.values())


def ask_voices(program):
    """The voices of the speech program, those in this computer's language first. Says nothing aloud."""
    kind = kind_of(program)
    how = {
        "powershell": ["-NoProfile", "-NonInteractive", "-Command", WINDOWS_VOICES],
        "say": ["-v", "?"],
        "spd-say": ["-L"],
    }.get(kind, ["--voices"])
    done = subprocess.run(
        [program, *how],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env={**os.environ, "LC_ALL": "en_US.UTF-8"} if kind == "say" else None,
        timeout=LIST_TIME,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        check=False,
    )
    mine = (locale.getlocale()[0] or "en").replace("_", "-").lower()
    if len(mine.partition("-")[0]) > 3:  # Windows says "English_United States"
        mine = "en"

    def far(voice):
        lang = voice[2].lower()
        return (lang != mine, lang[:2] != mine[:2], lang[:2] != "en", voice[1].lower())

    voices = sorted(read_voices(kind, done.stdout.decode("utf-8", "replace")), key=far)
    return [(name, f"{label} ({lang})" if lang not in ("", name) else label) for name, label, lang in voices]


def voice_choices():
    """The usual voice, yours, some of the others and a button for more."""
    voices, yours = found["voices"], config(NAME).get("voice") or ""
    out = [("", "The usual one")]
    if yours:
        out.append((yours, dict(voices or []).get(yours, yours)))
    if voices is None:
        return [*out, (MORE, "Show Voices")]
    rest = [v for v in voices if v[0] != yours]
    start = found["page"] * VOICES_SHOWN
    out += rest[start : start + VOICES_SHOWN]
    return [*out, (MORE, "More Voices")] if len(rest) > VOICES_SHOWN else out


def choose_voice(name):
    if name != MORE:
        cfg = config(NAME)
        cfg["voice"] = name
        save_config(NAME, cfg)
    elif found["voices"] is None:
        program = speaker(SETTINGS.store.espeak)
        try:
            found["voices"] = ask_voices(program) if program else []
        except (OSError, subprocess.SubprocessError) as e:
            log.warning("VcNarrator: no list of voices: %s", what(e))
        if not found["voices"]:
            found["voices"] = None
            notify("Voice Narrator found no voices. On Linux, install the free program espeak-ng.")
    else:
        found["page"] += 1
        if found["page"] * VOICES_SHOWN >= len(found["voices"]):
            found["page"] = 0


def other_program(_on):
    found.update(voices=None, page=0)


def test(kind):
    """The page's Test buttons."""
    hush()
    names = {"USER": ["Sam"], "DISPLAY_NAME": ["Sam"], "NICKNAME": ["Sam"]}
    say(fill(SETTINGS.get(kind + "Message"), names, "Lounge"))


if speaker() is None:
    SETUP = "install the free program espeak-ng"

SETTINGS = define_settings(
    NAME,
    {
        "voice": {
            "type": "select",
            "label": "Voice",
            "description": "Your computer's voices, those in your language first",
            "default": "",
            "options": voice_choices,
            "get": lambda: config(NAME).get("voice") or "",
            "set": choose_voice,
        },
        "test": {
            "type": "button",
            "label": "Test",
            "description": "Says a message aloud, as it is set up now",
            "options": [
                ("join", "Join"),
                ("leave", "Leave"),
                ("move", "Move"),
                ("mute", "Mute"),
                ("unmute", "Unmute"),
                ("deafen", "Deafen"),
                ("undeafen", "Undeafen"),
            ],
            "on_click": test,
        },
        "espeak": {
            "type": "bool",
            "label": "Use eSpeak",
            "description": "Speaks with the program espeak-ng, if you have it",
            "default": False,
            "on_change": other_program,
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
    """{"name", "type"}, both None when not known: READY only has the channels that changed since Phoenix's
    own copy."""
    return channels.get(cid) or oncord_guilds.channel(cid) or {"name": None, "type": None}


def ask_channel(cid, then=None):
    """Ask Discord for a channel off the gateway's thread, then call `then`."""

    def run():
        oncord_guilds.channel(cid, ask=True)
        if then:
            then()

    threading.Thread(target=run, daemon=True, name="oncord-vcnarrator").start()


def announce(kind, cid, names):
    """names: what fill() takes."""
    template = SETTINGS.get(kind + "Message")
    mine = me["channel"]

    def go():
        if me["channel"] != mine or not plugin_loader.is_on(NAME):
            return  # you left while Discord was asked for the name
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
    """The words of a name, one space apart. Emoji, underscores and decoration only separate words: a voice
    would spell them out."""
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


def kind_of(program):
    """From the path of a speech program: "powershell", "say", "spd-say" or "espeak-ng"."""
    return re.split(r"[\\/]", program)[-1].lower().removesuffix(".exe")


def command(text, program=None):
    """The Line that says `text`, or None without a speech program."""
    s = SETTINGS.store
    program = program or speaker(s.espeak)
    if program is None:
        return None
    volume = min(max(float(s.volume), 0.0), 1.0)
    rate = min(max(float(s.rate), 0.1), 10.0)
    words = min(max(round(175 * rate), 80), 450)  # a minute; 175 is normal
    kind = kind_of(program)
    if kind == "powershell":
        # Windows' rate is -10..10, where 10 is three times as fast
        speed = min(max(round(10 * math.log(rate, 3)), -10), 10)
        line = {"text": text, "voice": s.voice, "volume": round(100 * volume), "rate": speed}
        argv = [program, "-NoProfile", "-NonInteractive", "-Command", WINDOWS_SCRIPT]
        return Line(argv, env={"ONCORD_LINE": json.dumps(line)})
    if kind == "say":
        argv = [program, "-r", str(words)]
        if s.voice:
            argv += ["-v", s.voice]
        # [[...]] in the text are orders to the voice; the volume is the only one we let through
        loud = f"[[volm {volume:.2f}]] " if volume < 1 else ""
        return Line([*argv, "-f", "-"], loud + text.replace("[[", " ").replace("]]", " "), {"LC_ALL": "en_US.UTF-8"})
    if kind == "spd-say":
        # our rate is 0.1..10 (1 = normal), spd-say's is -100..100 (0 = normal): a log scale
        argv = [program, "--wait", "-r", str(round(100 * math.log10(rate))), "-i", str(round(200 * volume - 100))]
        if s.voice:
            argv += ["-y", s.voice]
        return Line([*argv, "--", text])
    # espeak: 80..450 words a minute, amplitude 100 is normal, -b 1 is UTF-8
    argv = [program, "-s", str(words), "-a", str(round(100 * volume))]
    if s.voice:
        argv += ["-v", s.voice]
    return Line([*argv, "-b", "1", "--stdin"], text)


_lines = collections.deque(maxlen=MOST_WAITING)  # Lines still to say; a full deque drops its oldest
_talk = {"thread": None, "process": None}
_talk_lock = threading.Lock()


def say(text):
    """Speak the text once it's its turn. False if it can't be said."""
    global _warned
    if not text:
        return False
    line = command(text)
    if line is None:
        if not _warned:
            _warned = True
            notify("Voice Narrator can't speak yet. Install the free program espeak-ng.")
        return False
    with _talk_lock:
        _lines.append(line)
        if _talk["thread"] is None:
            _talk["thread"] = threading.Thread(target=_speak, daemon=True, name="oncord-vcnarrator-voice")
            _talk["thread"].start()
    return True


def _speak():
    """Say the waiting lines one after the other, then end."""
    while True:
        with _talk_lock:
            _talk["process"] = None
            if not _lines:
                _talk["thread"] = None
                return
            line = _lines.popleft()
            try:
                process = _talk["process"] = subprocess.Popen(
                    line.argv,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    env={**os.environ, **line.env},
                    start_new_session=True,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except (OSError, ValueError) as e:  # ValueError: a zero byte in an argument
                log.warning("VcNarrator: the speech program didn't start: %s", what(e))
                continue
        try:
            process.communicate(line.stdin.encode("utf-8", "replace"), LONGEST)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        else:
            if process.returncode and _talk["process"] is process:  # not ended by hush()
                log.warning("VcNarrator: %s ended with error %s", kind_of(line.argv[0]), process.returncode)


def hush():
    """Stop talking and forget what was waiting."""
    with _talk_lock:
        _lines.clear()
        if _talk["process"] is not None:
            _talk["process"].terminate()
            _talk["process"] = None


def on_switch(on):
    if not on:
        hush()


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
    if before != after:
        hush()  # that was about the channel you left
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
