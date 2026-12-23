# SPDX-License-Identifier: GPL-3.0-or-later
"""Turns the Super Reactions you add into normal ones.
A Super Reaction is PUT .../reactions/<emoji>/@me with type=1 or burst=true in the query."""

import re
from urllib.parse import parse_qsl, urlencode

from oncord_api import define_settings

NAME = "NoSuperReactions"
DESCRIPTION = "Turns the super reactions you add into normal ones"
CATEGORY = "Chat"

SETTINGS = define_settings(
    NAME,
    {
        "forceNormalReactions": {
            "type": "bool",
            "label": "Force normal reactions",
            "description": "Adds a normal reaction whenever you pick a super one",
            "default": True,
        },
    },
)

REACT = re.compile(r"^/channels/\d+/messages/\d+/reactions/[^/]+/@me$")


def on_request(req):
    if not SETTINGS.store.forceNormalReactions:
        return
    if req.method != "PUT" or not REACT.match(req.oncord_path) or "?" not in req.path:
        return
    path, query = req.path.split("?", 1)
    q = parse_qsl(query, keep_blank_values=True)
    fixed = [(k, "0" if k == "type" else "false" if k == "burst" else v) for k, v in q]
    if fixed != q:
        req.path = path + "?" + urlencode(fixed)
