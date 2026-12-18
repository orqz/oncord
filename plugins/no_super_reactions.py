import re
from urllib.parse import parse_qsl, urlencode

NAME = "NoSuperReactions"
DESCRIPTION = "Always add normal reactions, never Super Reactions"
ENABLED_BY_DEFAULT = False

REACT = re.compile(r"^/channels/\d+/messages/\d+/reactions/[^/]+/@me$")


def on_request(req):
    if req.method != "PUT" or not REACT.match(req.oncord_path) or "?" not in req.path:
        return
    path, query = req.path.split("?", 1)
    q = parse_qsl(query, keep_blank_values=True)
    fixed = [(k, "0" if k == "type" else "false" if k == "burst" else v) for k, v in q]
    if fixed != q:
        req.path = path + "?" + urlencode(fixed)
