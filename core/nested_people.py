# SPDX-License-Identifier: GPL-3.0-or-later
"""People in a message inside something else: the one replied to, a forwarded one, a post's newest one.

Phoenix takes the looks of a message's author from every answer, but of someone inside such a message only if it
doesn't know them yet. What a plugin changed about them would never show, so they are sent once more as members
(oncord_api.member_events). Used by gateway.py and http_traffic.py, on the proxy's loop.
"""

import collections
import copy
import re

import injector
import oncord_api
import plugin_loader
from logs import log
from settings_store import debug

INSIDE = ("referenced_message", "message_snapshots", "most_recent_message", "most_recent_messages")
EVENTS = ("MESSAGE_CREATE", "MESSAGE_UPDATE", "THREAD_LIST_SYNC")
KEEP = 5000
LOOKS = ("primary_guild", "clan", "display_name_styles")  # what Debug logging tells about

_shown = oncord_api.Recent(KEEP)  # user id -> what Phoenix was sent
_plugins = {"active": None}


def find(data, source=""):
    """Everyone in the messages inside data, for refresh(). Call it before the plugins change data. source: the event
    or address it's from."""
    found = {}

    def look(d):
        for key in INSIDE:
            if d.get(key):
                for user in oncord_api.users_in(d[key]):
                    found.setdefault(id(user), (user, copy.deepcopy(user), f"{key} in {source}"))

    oncord_api.walk(data, look)
    return list(found.values())


def refresh(people):
    """After the plugins: tell Phoenix about those they changed, or no longer change."""
    if not people:
        return
    active = plugin_loader.active()
    if _plugins["active"] is not active:  # what Phoenix has may be from a time with other plugins
        _plugins["active"] = active
        for uid in list(_shown):
            _shown[uid] = None
    new, lines = {}, collections.Counter()
    for user, before, place in people:
        uid = str(user["id"])
        changed = user != before
        if (changed or uid in _shown) and _shown.get(uid) != user:
            new[uid] = _shown[uid] = copy.deepcopy(user)
        if debug():
            lines[_describe(user, before, place, uid in new, changed)] += 1
    for line, count in lines.items():
        log.info("%s person(s), %s", count, line)
    for event, data in oncord_api.member_events(new.values()):
        injector.send_event(event, data)


def _describe(user, before, place, sent, changed):
    """For Debug logging: only which fields there are, never what is in them."""

    def kind(node, key):
        value = node.get(key)
        if value is None:
            return "null" if key in node else "missing"
        if not isinstance(value, dict):
            return "something else"
        return "with a tag" if value.get("tag") else "without a tag" if "tag" in value else "there"

    if str(user["id"]) == str(oncord_api.my_id()):
        return f"{_no_ids(place)}: yourself, left alone"
    looks = ", ".join(f"{key} {kind(before, key)} -> {kind(user, key)}" for key in LOOKS)
    what = "sent again" if sent else "sent before" if changed else "not changed"
    return f"{_no_ids(place)}: {what}. {looks}. Fields: {' '.join(sorted(before))}"


def _no_ids(place):
    return re.sub(r"\d{5,}", "#", place)


def reset():
    """A new Phoenix knows nothing of this."""
    _shown.clear()
