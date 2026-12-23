# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows oncord's own lines, or yours, on the connecting screen instead of Phoenix's tip. The lines are oncord's and live in native.c, which reads the settings from native-state.txt."""

from oncord_api import define_settings

NAME = "LoadingQuotes"
DESCRIPTION = "Shows oncord's own lines, or yours, while Discord connects"
CATEGORY = "Appearance"
HOW = "You only see them when connecting takes a while"
NATIVE = True
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "enablePhoenixTips": {
            "type": "bool",
            "label": "Keep Discord's tips",
            "description": "Mixes Discord's own tips in with the lines",
            "default": False,
        },
        "additionalQuotes": {
            "type": "string",
            "label": "Your own lines",
            "description": "Adds these lines, split at the separator",
            "default": "",
        },
        "additionalQuotesDelimiter": {
            "type": "string",
            "label": "Separator",
            "description": "Splits your lines at this text",
            "default": "|",
        },
    },
)
