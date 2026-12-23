# SPDX-License-Identifier: GPL-3.0-or-later
"""Takes the game you're playing out of the presence Phoenix sends, with a button beside the microphone (native.c)
and a setting. Music, streams and your custom status stay."""

from oncord_api import PLAYING, define_settings, presence_of, resend_presence

NAME = "GameActivityToggle"
DESCRIPTION = "Switches your game activity on and off in one step"
CATEGORY = "Privacy"
NATIVE = True
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "showCurrentGame": {
            "type": "bool",
            "label": "Game activity",
            "description": "Shows the game you're playing on your profile",
            "default": True,
            "on_change": lambda _v: resend_presence(),
        },
    },
)


def on_send(op, d):
    if SETTINGS.store.showCurrentGame:
        return False
    p = presence_of(op, d)
    acts = p.get("activities") if p else None
    if not isinstance(acts, list):
        return False
    kept = [a for a in acts if not (isinstance(a, dict) and a.get("type") == PLAYING)]
    if len(kept) == len(acts):
        return False
    p["activities"] = kept
    return True


def on_command(args):
    """A click on the button: what it should be now."""
    if args in ("on", "off"):
        SETTINGS.set("showCurrentGame", args == "on")
