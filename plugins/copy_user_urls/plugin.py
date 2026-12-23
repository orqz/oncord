# SPDX-License-Identifier: GPL-3.0-or-later
"""Copies the link to someone's profile from their right-click menu."""

from oncord_api import copy_text, user_menu

NAME = "CopyUserURLs"
DESCRIPTION = "Copies the link to someone's profile"
LABEL = "Copy Profile Links"
CATEGORY = "Profiles"
HOW = "Right-click a person, then oncord"
RESTART_NEEDED = False


def menu_copy(uid, _gid):
    link = "https://discord.com/users/" + uid
    return f"Copied {link}" if copy_text(link) else f"Couldn't reach the clipboard; here it is: {link}"


user_menu(NAME, "copy", "Copy Profile Link", menu_copy)
