# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows an open folder's servers in a bar beside the server list, and closes the other folders when you open one."""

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
        "closeAllFolders": {
            "type": "bool",
            "label": "Close on a server outside",
            "description": "Closes all folders when you go to a server that is in none",
            "default": False,
        },
        "closeAllHomeButton": {
            "type": "bool",
            "label": "Close on Home",
            "description": "Closes all folders when you go to your direct messages",
            "default": False,
        },
        "closeServerFolder": {
            "type": "bool",
            "label": "Close after picking a server",
            "description": "Closes the folder once you go to a server in it",
            "default": False,
        },
        "forceOpen": {
            "type": "bool",
            "label": "Open the server's folder",
            "description": "Opens the folder of the server you go to, unless it closes after picking",
            "default": False,
        },
    },
)
