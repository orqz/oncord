# SPDX-License-Identifier: GPL-3.0-or-later

import math
import re
from urllib.parse import parse_qsl, urlencode

from oncord_api import define_settings

NAME = "NoSuperReactions"
DESCRIPTION = "Turns the super reactions you add into normal ones"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False

SETTINGS = define_settings(
    NAME,
    {
        "superReactByDefault": {
            "type": "bool",
            "label": "Super react by default",
            "description": "The reaction picker opens on burst reactions",
            "default": True,
            "hidden": True,
        },
        "unlimitedSuperReactionPlaying": {
            "type": "bool",
            "label": "Unlimited Super Reaction playing",
            "description": "Let every burst reaction animate",
            "default": False,
            "hidden": True,
        },
        "superReactionPlayingLimit": {
            "type": "number",
            "label": "Super Reaction playing limit",
            "description": "How many burst reactions may animate together (0: none)",
            "default": 20,
            "hidden": True,
        },
        "forceNormalReactions": {
            "type": "bool",
            "label": "Force normal reactions",
            "description": "Adds a normal reaction whenever you pick a super one",
            "default": True,
        },
    },
)

REACT = re.compile(r"^/channels/\d+/messages/\d+/reactions/[^/]+/@me$")


def should_play_burst_reaction(playing_count):
    store = SETTINGS.store
    return playing_count < (math.inf if store.unlimitedSuperReactionPlaying else store.superReactionPlayingLimit)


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
