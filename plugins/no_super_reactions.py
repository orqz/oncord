import re
from urllib.parse import parse_qsl, urlencode

from oncord_api import define_settings

NAME = "NoSuperReactions"
DESCRIPTION = "Customize the limit of Super Reactions playing at once, and super react by default"
ENABLED_BY_DEFAULT = False

SETTINGS = define_settings(NAME, {
    "superReactByDefault": {"type": "bool", "label": "Super react by default",
                            "description": "Reaction picker will default to Super Reactions", "default": True},
    "unlimitedSuperReactionPlaying": {"type": "bool", "label": "Unlimited Super Reaction playing",
                                      "description": "Remove the limit on Super Reactions playing at once",
                                      "default": False},
    "superReactionPlayingLimit": {"type": "number", "label": "Super Reaction playing limit",
                                  "description": "Max Super Reactions to play at once. 0 to disable playing Super Reactions",
                                  "default": 20},
    "forceNormalReactions": {"type": "bool", "label": "Force normal reactions",
                             "description": "Always add normal reactions, never Super Reactions (oncord extra)",
                             "default": True},
})

REACT = re.compile(r"^/channels/\d+/messages/\d+/reactions/[^/]+/@me$")


def should_play_burst_reaction(playing_count):
    if SETTINGS.store.unlimitedSuperReactionPlaying:
        return True
    return SETTINGS.store.superReactionPlayingLimit > playing_count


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
