# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows on a reply's preview when the message it answers was sent.

"[3:45 PM]" if both are from the same day, else "[Yesterday at 3:45 PM]", "[Last Monday at 3:45 PM]" or "[12/18/2026]".
native-reply-timestamps.txt must have it before Phoenix draws the reply.
"""

import datetime

import chat_rows

NAME = "ReplyTimestamp"
DESCRIPTION = "Shows when the message being replied to was sent"
CATEGORY = "Chat"
NATIVE = True
RESTART_NEEDED = False

EVENTS = chat_rows.EVENTS
FILE = chat_rows.ChatFile("reply-timestamps")


def local(ms):
    return datetime.datetime.fromtimestamp(ms / 1000.0)


def short_time(t):
    return f"{t.hour % 12 or 12}:{t.minute:02d} {'AM' if t.hour < 12 else 'PM'}"


def calendar(t, now=None):
    """The day a message was sent as you'd say it now; a date after a week."""
    now = now or datetime.datetime.now()
    days = (t.date() - now.date()).days
    if days == 0:
        return f"Today at {short_time(t)}"
    if days == -1:
        return f"Yesterday at {short_time(t)}"
    if -7 < days < 0:
        return f"Last {t:%A} at {short_time(t)}"
    return f"{t.month:02d}/{t.day:02d}/{t.year}"


def text_of(m, now=None):
    """A reply's preview text, or None (not a reply, or its message unknown)."""
    if not m or not m.ref:
        return None
    ref, base = local(chat_rows.created_ms(m.ref)), local(chat_rows.created_ms(m.id))
    inner = short_time(ref) if ref.date() == base.date() else calendar(ref, now)
    return f"[{inner}]"


def _store(msgs):
    changed = False
    for m in msgs:
        changed |= FILE.set(m.id, text_of(m))
    if changed:
        FILE.write()


def on_response(req, data):
    _store(chat_rows.MODEL.on_response(req, data))
    return False


def on_dispatch(event, data):
    m = chat_rows.MODEL.on_dispatch(event, data)
    if m:
        _store([m])
    return False
