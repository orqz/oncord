# SPDX-License-Identifier: GPL-3.0-or-later
"""Keeps animated emojis, GIFs, stickers, avatars, server icons and server banners moving. Phoenix plays only what is
on screen, and nothing with reduced motion on."""

from oncord_api import define_settings

NAME = "AlwaysAnimate"
DESCRIPTION = "Plays animated emojis, GIFs and stickers whatever Discord's own settings say"
CATEGORY = "Appearance"
NATIVE = True
RESTART_NEEDED = True

SETTINGS = define_settings(
    NAME,
    {
        "avatars": {
            "type": "bool",
            "label": "Avatars",
            "description": "Plays the animated avatars you can see after a restart, which uses more CPU",
            "default": False,
        },
        "icons": {
            "type": "bool",
            "label": "Server icons",
            "description": "Plays the server list's animated icons after a restart, which uses more CPU",
            "default": False,
        },
        "banners": {
            "type": "bool",
            "label": "Server banners",
            "description": "Plays the banner above the channels without end, which uses more CPU",
            "default": False,
        },
    },
)
