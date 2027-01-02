# SPDX-License-Identifier: GPL-3.0-or-later
"""Sets the staff flag on this PC's copy of your account, which Phoenix looks at before it shows those pages. Discord's
server never gets it."""

from oncord_api import drop_ours, my_id

NAME = "Experiments"
DESCRIPTION = "Enables Discord's Staff, Experiments and Developer Options pages"
CATEGORY = "Developer"
RISK = "Opens pages made for Discord's staff, and a switch there can break your Discord"
RESTART_NEEDED = True
EVENTS = ("READY", "USER_UPDATE")

shown = set()


def on_dispatch(event, data):
    if event not in EVENTS or not isinstance(data, dict):
        return False
    user = data.get("user") if event == "READY" else data  # USER_UPDATE: you changed your profile
    if not isinstance(user, dict) or (user.get("flags") or 0) & 1:
        return False
    if event == "USER_UPDATE" and ("flags" not in user or str(user.get("id")) != str(my_id())):
        return False
    user["flags"] = (user.get("flags") or 0) | 1
    shown.add(user["flags"])
    return True


def on_save(req):
    if req.oncord_path == "/users/@me" and shown:
        drop_ours(req, {"flags": shown})
