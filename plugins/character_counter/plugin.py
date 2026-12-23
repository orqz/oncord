# SPDX-License-Identifier: GPL-3.0-or-later
"""Counts your message's characters in the chat bar, "152/2000".
native.c makes Phoenix's own counter, which normally shows only near the limit, always show."""

from oncord_api import define_settings

NAME = "CharacterCounter"
DESCRIPTION = "Counts the characters of your message in the chat bar"
CATEGORY = "Chat"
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
