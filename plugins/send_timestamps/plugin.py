# SPDX-License-Identifier: GPL-3.0-or-later
"""Turns times you write into Discord timestamps.

`18:30`, `24:00`, `12:00 AM` or `0:13PM` in backticks becomes <t:UNIX:t>: that time today in your time zone, or tomorrow
if it has passed. The clock in the chat bar opens a window to pick any time (native.c). oncordShortTimestamps also turns
<t:18:30> and <t:9:05:R> into today's timestamp, in edits too.
"""

import re
from datetime import datetime, time, timedelta

from oncord_api import copy_text, define_settings, json_body, notice, outgoing_message, set_json_body

NAME = "SendTimestamps"
DESCRIPTION = "Turns times you write into timestamps for everyone's time zone"
CATEGORY = "Chat"
NATIVE = True  # the button in the chat bar
PARTLY_NATIVE = True
RESTART_NEEDED = False
HOW = None

SETTINGS = define_settings(
    NAME,
    {
        "replaceMessageContents": {
            "type": "bool",
            "label": "Times in backticks",
            "description": "Turns a time you put in backticks into a timestamp",
            "default": True,
        },
        "oncordShortTimestamps": {
            "type": "bool",
            "label": "Short codes",
            "description": "Turns codes like <t:15:30> into timestamps too",
            "default": False,
        },
    },
)

BACKTICK = re.compile(r"`(\d{1,2}):(\d{2}) ?(AM|PM)?`", re.I)
NEW_POST = re.compile(r"^/channels/\d+/threads$")  # in a forum, with its first message inside
CODE = re.compile(r"<t:\d+:[tTdDfFsSR]>")  # what the window makes
SHORT = re.compile(r"<t:([01]?\d|2[0-3]):([0-5]\d)(?::([tTdDfFR]))?>")


def minutes_into_day(hour, minute, half):
    """Minutes after midnight for a written time (24:00 is 1440), None if no clock shows it."""
    if minute > 59 or hour > (12 if half else 24):
        return None
    if half:
        hour = hour % 12 + (12 if half.upper() == "PM" else 0)
    total = hour * 60 + minute
    return total if total <= 24 * 60 else None


def next_unix(minutes, now):
    """When the clock next shows this time, as a unix time. The minute we are in counts."""
    midnight = datetime.combine(now.date(), time())
    # counted without a time zone, so a clock change in between doesn't shift the hour
    today, tomorrow = (int((midnight + timedelta(days=d, minutes=minutes)).timestamp()) for d in (0, 1))
    return today if today + 60 > now.timestamp() else tomorrow


def convert(text, now=None):
    """`HH:MM` (with optional AM/PM) -> <t:UNIX:t>. Times no clock shows stay as written."""
    now = now or datetime.now().astimezone()

    def one(m):
        minutes = minutes_into_day(int(m[1]), int(m[2]), m[3])
        return m[0] if minutes is None else f"<t:{next_unix(minutes, now)}:t>"

    return BACKTICK.sub(one, text)


def convert_short(text, now=None):
    """<t:HH:MM> / <t:HH:MM:style> -> <t:UNIX:style>, today."""
    now = now or datetime.now().astimezone()

    def one(m):
        when = now.replace(hour=int(m.group(1)), minute=int(m.group(2)), second=0, microsecond=0)
        return "<t:{}:{}>".format(int(when.timestamp()), m.group(3) or "t")

    return SHORT.sub(one, text)


def on_request(req):
    body = message = outgoing_message(req)
    if req.method == "POST" and NEW_POST.match(req.oncord_path):
        body = json_body(req)
        message = body.get("message") if isinstance(body, dict) else None
    if not isinstance(message, dict) or not isinstance(message.get("content"), str):
        return
    new = message["content"]
    if SETTINGS.store.replaceMessageContents and req.method == "POST":  # not in edits
        new = convert(new)
    if SETTINGS.store.oncordShortTimestamps and "<t:" in new:
        new = convert_short(new)
    if new != message["content"]:
        message["content"] = new
        set_json_body(req, body)


def on_command(args):
    """The window's Copy: "copy <t:UNIX:f>"."""
    what, _, code = args.partition(" ")
    if what == "copy" and CODE.fullmatch(code):
        notice(f"Copied {code}" if copy_text(code) else f"Couldn't reach the clipboard; here it is: {code}", NAME)
