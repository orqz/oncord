# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import DROP, define_settings

NAME = "NoBlockedMessages"
DESCRIPTION = "Removes every trace of blocked people's messages"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
BLOCKED = 2

SETTINGS = define_settings(
    NAME,
    {
        "ignoreMessages": {
            "type": "bool",
            "label": "Ignore messages",
            "description": "Drop new messages from blocked people (and ignored ones, if the next switch is on)",
            "default": False,
            "hidden": True,
        },
        "applyToIgnoredUsers": {
            "type": "bool",
            "label": "Ignored users too",
            "description": "Treats people you ignore like people you blocked",
            "default": True,
        },
    },
)

blocked = set()
ignored = set()


def rel_user_id(r):
    return r.get("user_id") or r.get("id") or (r.get("user") or {}).get("id")


def author_id(m):
    return (m.get("author") or {}).get("id") if isinstance(m, dict) else None


def track(r):
    """Update the two sets from a relationship object, full or partial."""
    if not isinstance(r, dict):
        return
    uid = rel_user_id(r)
    if not uid:
        return
    if "type" in r:
        (blocked.add if r["type"] == BLOCKED else blocked.discard)(uid)
    if "user_ignored" in r:
        (ignored.add if r["user_ignored"] else ignored.discard)(uid)


def hidden_people():
    return blocked | ignored if SETTINGS.store.applyToIgnoredUsers else blocked


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event == "READY":
        blocked.clear()
        ignored.clear()
        for r in data.get("relationships") or []:
            track(r)
    elif event in ("RELATIONSHIP_ADD", "RELATIONSHIP_UPDATE"):
        track(data)
    elif event == "RELATIONSHIP_REMOVE":
        uid = rel_user_id(data)
        blocked.discard(uid)
        ignored.discard(uid)
    elif event == "MESSAGE_CREATE" and author_id(data) in hidden_people():
        return DROP
    return False


def on_response(req, data):
    if req.oncord_path.endswith("/messages") and isinstance(data, list):
        people = hidden_people()
        kept = [m for m in data if author_id(m) not in people]
        if len(kept) != len(data):
            data[:] = kept
            return True
    return False
