# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import walk

NAME = "NoHangStatus"
DESCRIPTION = "Hides the hang status that people set in voice channels"
CATEGORY = "Voice"
ENABLED_BY_DEFAULT = False


def trim(d):
    acts = d.get("activities")
    if isinstance(acts, list) and any(isinstance(a, dict) and a.get("type") == 6 for a in acts):
        d["activities"] = [a for a in acts if not (isinstance(a, dict) and a.get("type") == 6)]
        return True
    return False


def on_dispatch(event, data):
    if "PRESENCE" in event or event in (
        "READY",
        "READY_SUPPLEMENTAL",
        "GUILD_CREATE",
        "GUILD_MEMBER_LIST_UPDATE",
        "PASSIVE_UPDATE_V2",
    ):
        return walk(data, trim)
