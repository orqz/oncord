# SPDX-License-Identifier: GPL-3.0-or-later
"""Sets another status while a game runs, unless you're invisible.
Only the presence this Phoenix sends is changed, and it sends a new one when the game closes."""

from oncord_api import PLAYING, define_settings, presence_of, resend_presence

NAME = "AutoDndWhilePlaying"
DESCRIPTION = "Changes your status while a game runs and puts it back afterwards"
CATEGORY = "Utility"


def _changed(_value):
    resend_presence()


SETTINGS = define_settings(
    NAME,
    {
        "statusToSet": {
            "type": "select",
            "label": "Status to set",
            "description": "Your status while a game runs",
            "default": "dnd",
            "options": [
                ("online", "Online"),
                ("idle", "Idle"),
                ("dnd", "DND (no notifications)"),
                ("invisible", "Invisible"),
            ],
            "on_change": _changed,
        },
    },
)


def on_send(op, d):
    p = presence_of(op, d)
    if not p:
        return False
    acts = p.get("activities") or []
    if not any(isinstance(a, dict) and a.get("type") == PLAYING for a in acts):
        return False
    target = SETTINGS.store.statusToSet
    if p.get("status") in (target, "invisible"):
        return False
    p["status"] = target
    return True
