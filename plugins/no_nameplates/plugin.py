# SPDX-License-Identifier: GPL-3.0-or-later
"""Takes the nameplate, the picture behind someone's name, out of a user's collectibles. A profile's list
of the same name, for its effect, stays."""

from oncord_api import my_id, walk

NAME = "NoNameplates"
DESCRIPTION = "Hides the pictures behind other people's names in the lists"
CATEGORY = "Appearance"


def clear(d):
    worn = d.get("collectibles")
    if not isinstance(worn, dict) or "nameplate" not in worn or d.get("id") == my_id():
        return False
    # None, not a missing field: it also clears what Phoenix cached
    d["collectibles"] = {k: v for k, v in worn.items() if k != "nameplate"} or None
    return True


def on_dispatch(event, data):
    return walk(data, clear)


def on_response(req, data):
    return walk(data, clear)


on_resend = on_dispatch
