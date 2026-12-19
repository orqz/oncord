import re
from datetime import datetime, timedelta

from oncord_api import SEND_MESSAGE, define_settings, outgoing_message, set_json_body

NAME = "SendTimestamps"
DESCRIPTION = "Send timestamps easily via chat box button & text shortcuts. Read the extended description!"
ENABLED_BY_DEFAULT = False

SETTINGS = define_settings(NAME, {
    "replaceMessageContents": {"type": "bool", "label": "Replace message contents",
                               "description": "Replace timestamps in message contents", "default": True},
    "oncordShortTimestamps": {"type": "bool", "label": "oncord <t:HH:MM> shortcut",
                              "description": "Also turn <t:HH:MM> and <t:HH:MM:R> (any style) into timestamps, "
                                             "in sent and edited messages (oncord extra)",
                              "default": False},
})

BACKTICK = re.compile(r"`(\d{1,2}):(\d{2}) ?(AM|PM)?`", re.I)
SHORT = re.compile(r"<t:([01]?\d|2[0-3]):([0-5]\d)(?::([tTdDfFR]))?>")


def parse_time(m, now=None):
    now = now or datetime.now().astimezone()
    hour, minute, ampm = int(m.group(1)), int(m.group(2)), m.group(3)
    if minute > 59:
        return m.group(0)
    if ampm:
        if hour > 12:
            return m.group(0)
        hour = hour % 12 + (12 if ampm.upper() == "PM" else 0)
    elif hour > 24 or (hour == 24 and minute):
        return m.group(0)
    day = now.date()
    if hour == 24:
        hour, day = 0, day + timedelta(days=1)
    when = datetime(day.year, day.month, day.day, hour, minute).astimezone(now.tzinfo)
    if now > when:
        day += timedelta(days=1)
        when = datetime(day.year, day.month, day.day, hour, minute).astimezone(now.tzinfo)
    return "<t:{}:t>".format(int(when.timestamp()))


def convert(text, now=None):
    return BACKTICK.sub(lambda m: parse_time(m, now), text)


def convert_short(text, now=None):
    now = now or datetime.now().astimezone()

    def one(m):
        when = now.replace(hour=int(m.group(1)), minute=int(m.group(2)), second=0, microsecond=0)
        return "<t:{}:{}>".format(int(when.timestamp()), m.group(3) or "t")
    return SHORT.sub(one, text)


def on_request(req):
    body = outgoing_message(req)
    if not isinstance(body, dict) or not isinstance(body.get("content"), str):
        return
    new = body["content"]
    if SETTINGS.store.replaceMessageContents and req.method == "POST" and SEND_MESSAGE.match(req.oncord_path):
        new = convert(new)
    if SETTINGS.store.oncordShortTimestamps and "<t:" in new:
        new = convert_short(new)
    if new != body["content"]:
        body["content"] = new
        set_json_body(req, body)
