# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import define_settings

NAME = "CharacterCounter"
DESCRIPTION = "Counts the characters of your message in the chat bar"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
NATIVE = True
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "colorEffects": {
            "type": "bool",
            "label": "Colour effects",
            "description": "Colours the count as you get close to the limit",
            "default": True,
        },
    },
)
