# SPDX-License-Identifier: GPL-3.0-or-later
"""Hides other people's games, music and watch-alongs. Custom statuses and streams stay."""

from oncord_api import my_id, walk

NAME = "HideActivities"
DESCRIPTION = "Hides what other people are playing or listening to"
CATEGORY = "Appearance"
HIDDEN_TYPES = (0, 2, 3, 5)  # playing, listening, watching, competing


def trim(d):
    acts = d.get("activities")
    if not isinstance(acts, list) or not acts:
        return False
    user = d.get("user")
    uid = d.get("user_id") or (user.get("id") if isinstance(user, dict) else None)
    if "session_id" in d or (uid is not None and uid == my_id()):
        return False  # your own: a session names nobody
    kept = [a for a in acts if not (isinstance(a, dict) and a.get("type") in HIDDEN_TYPES)]
    if len(kept) == len(acts):
        return False
    d["activities"] = kept
    if "game" in d:
        d["game"] = None
    return True


EVENTS = (
    "READY",
    "READY_SUPPLEMENTAL",
    "GUILD_CREATE",
    "GUILD_MEMBERS_CHUNK",
    "GUILD_MEMBER_LIST_UPDATE",
    "PASSIVE_UPDATE_V2",
    "PRESENCE_UPDATE",
    "PRESENCES_REPLACE",
)


def on_dispatch(event, data):
    if "PRESENCE" in event or event in (
        "READY",
        "READY_SUPPLEMENTAL",
        "GUILD_CREATE",
        "GUILD_MEMBERS_CHUNK",
        "GUILD_MEMBER_LIST_UPDATE",
        "PASSIVE_UPDATE_V2",
    ):
        return walk(data, trim)
