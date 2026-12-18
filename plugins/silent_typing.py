import re

from oncord_api import block

NAME = "SilentTyping"
DESCRIPTION = "Hide your typing indicator from everyone"

TYPING = re.compile(r"^/channels/\d+/typing$")


def on_request(req):
    if req.method == "POST" and TYPING.match(req.oncord_path):
        return block(204)
