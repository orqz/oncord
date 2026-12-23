# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows an open folder's servers in a bar beside the server list, and closes the other folders when you
open one: the sidebar and closeOthers options of Vencord's betterFolders. A folder opened with the keyboard
or from its menu leaves the others open."""

from oncord_api import define_settings

NAME = "BetterFolders"
DESCRIPTION = "Opens server folders in their own bar beside the server list, one at a time"
CATEGORY = "Servers & Members"
NATIVE = True
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "sidebar": {
            "type": "bool",
            "label": "Show an open folder's servers in their own bar",
            "description": "Shows them beside the server list, where they can't be dragged",
            "default": True,
        },
        "closeOthers": {
            "type": "bool",
            "label": "Only one open folder",
            "description": "Closes the other folders when you open one",
            "default": True,
        },
    },
)
