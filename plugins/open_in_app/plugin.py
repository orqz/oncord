# SPDX-License-Identifier: GPL-3.0-or-later
"""Opens links to Spotify, Steam and others in their desktop apps. native.c changes the link when Phoenix hands it to
the OS; the message still shows, and copies, the web link."""

from oncord_api import define_settings

NAME = "OpenInApp"
DESCRIPTION = "Opens links to Spotify, Steam, Epic Games, Tidal and Apple Music in their apps"
CATEGORY = "Utility"
NATIVE = True
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "spotify": {
            "type": "bool",
            "label": "Spotify",
            "description": "Opens songs, albums, artists, playlists and podcasts in Spotify",
            "default": True,
        },
        "steam": {
            "type": "bool",
            "label": "Steam",
            "description": "Opens store and community pages in Steam",
            "default": True,
        },
        "epic": {
            "type": "bool",
            "label": "Epic Games",
            "description": "Opens the page of a game in Epic's launcher",
            "default": True,
        },
        "tidal": {
            "type": "bool",
            "label": "Tidal",
            "description": "Opens songs, albums, artists, playlists and videos in Tidal",
            "default": True,
        },
        "itunes": {
            "type": "bool",
            "label": "Apple Music",
            "description": "Opens songs, albums and playlists in Apple Music",
            "default": True,
        },
    },
)
