import re
from datetime import datetime

from oncord_api import outgoing_message, set_json_body

NAME = "SendTimestamps"
DESCRIPTION = "Type <t:18:30> to send a time everyone sees in their own time zone"
ENABLED_BY_DEFAULT = False

SHORT = re.compile(r"<t:([01]?\d|2[0-3]):([0-5]\d)(?::([tTdDfFR]))?>")


def convert(text, now=None):
    now = now or datetime.now().astimezone()

    def one(m):
        when = now.replace(hour=int(m.group(1)), minute=int(m.group(2)), second=0, microsecond=0)
        return "<t:{}:{}>".format(int(when.timestamp()), m.group(3) or "t")
    return SHORT.sub(one, text)


def on_request(req):
    body = outgoing_message(req)
    if isinstance(body, dict) and isinstance(body.get("content"), str) and "<t:" in body["content"]:
        new = convert(body["content"])
        if new != body["content"]:
            body["content"] = new
            set_json_body(req, body)
