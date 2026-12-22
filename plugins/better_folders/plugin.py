# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import define_settings

NAME = "BetterFolders"
DESCRIPTION = "Closes other server folders when you open one"
CATEGORY = "Servers & Members"
ENABLED_BY_DEFAULT = False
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
