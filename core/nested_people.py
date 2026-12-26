# SPDX-License-Identifier: GPL-3.0-or-later
"""People in a message inside something else, such as the one replied to. Phoenix only takes their looks if it doesn't
know them yet, so what a plugin changed about them is sent once more as members."""

import copy

import injector
import oncord_api
import plugin_loader

INSIDE = ("referenced_message", "message_snapshots", "most_recent_message", "most_recent_messages")
EVENTS = ("MESSAGE_CREATE", "MESSAGE_UPDATE", "THREAD_LIST_SYNC")
KEEP = 5000

_shown = oncord_api.Recent(KEEP)  # user id -> what Phoenix was sent
_plugins = {"active": None}


def find(data):
    """[(user, a copy)]. Call it before the plugins change data."""
    found = []

    def look(d):
        for key in INSIDE:
            if d.get(key):
                found.extend(oncord_api.users_in(d[key]))

    oncord_api.walk(data, look)
    return [(u, copy.deepcopy(u)) for u in {id(u): u for u in found}.values()]


def refresh(people):
    """After the plugins: tell Phoenix about those they changed, or no longer change."""
    if not people:
        return
    active = plugin_loader.active()
    if _plugins["active"] is not active:  # what Phoenix has may be from a time with other plugins
        _plugins["active"] = active
        for uid in list(_shown):
            _shown[uid] = None
    new = {}
    for user, before in people:
        uid = str(user["id"])
        if (user != before or uid in _shown) and _shown.get(uid) != user:
            new[uid] = _shown[uid] = copy.deepcopy(user)
    for event, data in oncord_api.member_events(new.values()):
        injector.send_event(event, data)


def reset():
    """For a new Phoenix, which knows nothing of this."""
    _shown.clear()
