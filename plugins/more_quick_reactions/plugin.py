# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import define_settings

NAME = "MoreQuickReactions"
DESCRIPTION = "Offers more quick reactions when you point at a message"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
NATIVE = True
RESTART_NEEDED = True

SETTINGS = define_settings(
    NAME,
    {
        "reactionCount": {
            "type": "number",
            "label": "Reactions",
            "description": "How many quick reactions you get, from 1 to 20",
            "default": 5,
        },
    },
)
