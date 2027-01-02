# SPDX-License-Identifier: GPL-3.0-or-later
from oncord_api import drop_ours

NAME = "Experiments"
DESCRIPTION = "Enables Discord's Staff, Experiments and Developer Options pages"
CATEGORY = "Developer"
EVENTS = ("READY",)

shown = set()


def on_dispatch(event, data):
    if event != "READY" or not isinstance(data, dict):
        return False
    user = data.get("user")
    if not isinstance(user, dict) or (user.get("flags") or 0) & 1:
        return False
    user["flags"] = (user.get("flags") or 0) | 1
    shown.add(user["flags"])
    return True


def on_save(req):
    if req.oncord_path == "/users/@me" and shown:
        drop_ours(req, {"flags": shown})
