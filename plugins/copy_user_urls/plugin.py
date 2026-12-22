# SPDX-License-Identifier: GPL-3.0-or-later

import re

from oncord_api import copy_text, user_menu

NAME = "CopyUserURLs"
DESCRIPTION = "Copies the link to someone's profile"
LABEL = "Copy Profile Links"
CATEGORY = "Profiles"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

ID = re.compile(r"^(?:<@!?(\d{15,25})>|(\d{15,25}))$")


def on_command(args):
    ids = [m.group(1) or m.group(2) for m in (ID.match(w) for w in args.split()) if m]
    if not ids:
        return "Use: userurl <user id or @mention>"
    return "\n".join("https://discord.com/users/" + i for i in dict.fromkeys(ids))


def menu_copy(uid, gid):
    link = "https://discord.com/users/" + uid
    return f"Copied {link}" if copy_text(link) else f"Couldn't reach the clipboard; here it is: {link}"


user_menu(NAME, "copy", "Copy Profile Link", menu_copy)
