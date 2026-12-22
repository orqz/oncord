# SPDX-License-Identifier: GPL-3.0-or-later

import collections
from typing import NamedTuple

import chat_rows
from oncord_api import created_ms, define_settings, message_link, my_id, who

NAME = "MessageLatency"
DESCRIPTION = "Shows which messages took long to arrive"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
NATIVE = True
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "latency": {
            "type": "number",
            "label": "Delay",
            "description": "How many seconds late a message has to be",
            "default": 2,
        },
        "detectDiscordKotlin": {
            "type": "bool",
            "label": "Old Android app",
            "description": "Marks messages sent from the old Android app",
            "default": True,
        },
        "showMillis": {
            "type": "bool",
            "label": "Milliseconds",
            "description": "Shows the delay down to the millisecond",
            "default": False,
        },
        "ignoreSelf": {
            "type": "bool",
            "label": "Skip my messages",
            "description": "Leaves your own messages out",
            "default": False,
        },
        "markSlow": {
            "type": "bool",
            "label": "Write it below the message",
            "description": "Adds a small line with the delay below late messages",
            "default": False,
        },
    },
)

DAY = 24 * 60 * 60 * 1000  # ms, like everything below
OLD_ANDROID_FAST = 1471228928
NOT_A_CLOCK = 30 * DAY  # further off than this, the nonce isn't an id
LINE_MAX = 5 * 60 * 1000  # markSlow: a longer delay is more likely a clock that's slow
slow = collections.deque(maxlen=200)
COLOR = "f0b232"  # warning yellow

FILE = chat_rows.ChatFile("message-latency")
FILE.option("color", COLOR)


class Timing(NamedTuple):
    off: int  # ms late, below zero when the sender's clock is fast, 0 when not worth a mark
    old_android: bool


def gap(msg):
    """The ms between sending and arriving, or None when the message doesn't say."""
    try:
        ms = created_ms(msg["id"]) - created_ms(msg["nonce"])
    except (KeyError, TypeError, ValueError):
        return None
    return ms if abs(ms) < NOT_A_CLOCK else None


def is_mine(msg):
    return str((msg.get("author") or {}).get("id")) == str(my_id())


def timing(msg):
    """The Timing of a message to mark, or None."""
    s = SETTINGS.store
    off = gap(msg)
    if off is None or (msg.get("author") or {}).get("bot") or (s.ignoreSelf and is_mine(msg)):
        return None
    old_android = abs(off + OLD_ANDROID_FAST) < DAY
    if old_android:
        off += OLD_ANDROID_FAST
    shortest = 1 if s.showMillis else 1000  # less would read "0 seconds"
    if abs(off) < max(float(s.latency or 0) * 1000, shortest):
        off = 0
    found = Timing(off, old_android and bool(s.detectDiscordKotlin))
    return found if any(found) else None


def in_words(ms):
    exact = SETTINGS.store.showMillis
    rest, parts = ms, []
    for unit, size in (("day", DAY), ("hour", DAY // 24), ("minute", 60000)):
        count, rest = divmod(rest, size)
        parts.append((count, unit))
    parts.append((rest / 1000 if exact else rest // 1000, "second"))
    words = [f"{n:g} {unit}{'' if n == 1 else 's'}" for n, unit in parts if n]
    return " ".join(words if exact else words[:2])


def tooltip(t):
    said = []
    if t.off:
        words = in_words(abs(t.off))
        said.append(f"Sender's clock runs {words} fast." if t.off < 0 else f"Reached Discord {words} late.")
    if t.old_android:
        said.append("Probably sent from the old Android app.")
    return " ".join(said)


def label(t):
    """What to write behind a name in the chat."""
    if not t.off:
        return "· old Android app"
    words = in_words(abs(t.off))
    return f"· clock {words} fast" if t.off < 0 else f"· {words} late"


def on_dispatch(event, data):
    if event != "MESSAGE_CREATE" or not isinstance(data, dict):
        return False
    t = timing(data)
    if not t:
        return False
    slow.append({"link": message_link(data), "who": who(data.get("author")), "text": tooltip(t)})
    if FILE.set(data.get("id"), label(t)):
        FILE.write()
    text = data.get("content")
    if (
        SETTINGS.store.markSlow
        and 0 < t.off < LINE_MAX
        and not t.old_android
        and not is_mine(data)
        and isinstance(text, str)
    ):
        data["content"] = (text + "\n" if text else "") + f"-# took {in_words(t.off)} to send"
        return True
    return False


def on_command(args):
    a = args.strip().lower()
    if a == "clear":
        slow.clear()
        return "Cleared the list of slow messages."
    if a:
        return "Use: latency (the slow messages seen, newest first) · latency clear"
    if not slow:
        return f"Nothing late so far (flagging from {SETTINGS.store.latency}s)."
    lines = [f"**Slow messages** (newest first, threshold {SETTINGS.store.latency}s)"]
    for e in list(slow)[::-1][:15]:
        lines.append("- {}: {} {}".format(e["who"], e["text"], e["link"]))
    return "\n".join(lines)
