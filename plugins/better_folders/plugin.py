# SPDX-License-Identifier: GPL-3.0-or-later
"""Closes the other server folders when you open one, the closeOthers option of Vencord's betterFolders.
A folder opened with the keyboard or from its menu leaves the others open."""

from oncord_api import define_settings

NAME = "BetterFolders"
DESCRIPTION = "Closes other server folders when you open one"
CATEGORY = "Servers & Members"
NATIVE = True
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "closeOthers": {
            "type": "bool",
            "label": "Only one open folder",
            "description": "Closes the other folders when you open one",
            "default": True,
        },
    },
)
