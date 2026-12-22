# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import define_settings

NAME = "MessageClickActions"
DESCRIPTION = "Starts an edit or a reply when you double click a message"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
NATIVE = True
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "enableDoubleClickToEdit": {
            "type": "bool",
            "label": "Double click to edit",
            "description": "Edits your own message when you double click it",
            "default": True,
        },
        "enableDoubleClickToReply": {
            "type": "bool",
            "label": "Double click to reply",
            "description": "Replies to someone else's message when you double click it",
            "default": True,
        },
        "requireModifier": {
            "type": "bool",
            "label": "Hold a key",
            "description": "Reacts only while you hold Ctrl or Shift, or Cmd on a Mac",
            "default": False,
        },
    },
)
