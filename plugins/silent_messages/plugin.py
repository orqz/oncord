# SPDX-License-Identifier: GPL-3.0-or-later
"""Sends your messages as @silent (SUPPRESS_NOTIFICATIONS).

The bell in the chat bar ("Send silently" in the settings) turns itself off after one message, so it can't be forgotten.
With persistState off it belongs to the first channel you send in: a message in another channel goes out normally and
turns it off. Phoenix sends a message again if no answer comes; that one stays silent too.
"""

import re

from host import config
from oncord_api import SEND_MESSAGE, SUPPRESS_NOTIFICATIONS, define_settings, json_body, set_json_body

NAME = "SilentMessages"
DESCRIPTION = "Sends your next message without a notification"
HOW = None
CATEGORY = "Chat"
NATIVE = True  # the button in the chat bar
PARTLY_NATIVE = True
RESTART_NEEDED = False
SETUP = "click the bell in the chat bar"

NEW_POST = re.compile(r"^/channels/(\d+)/threads$")  # in a forum, with its first message inside


def switched(on):
    state["channel"] = None
    if on and "autoDisable" not in config(NAME):  # so kept_on() can tell this switch from an old one
        SETTINGS.set("autoDisable", SETTINGS.store.autoDisable)


def kept_on():
    """Who had it on before v0.2.3, when it didn't turn itself off, keeps that."""
    if "autoDisable" not in config(NAME):
        SETTINGS.set("autoDisable", False)
    return not SETTINGS.store.autoDisable


SETTINGS = define_settings(
    NAME,
    {
        "silent": {
            "type": "bool",
            "label": "Send silently",
            "description": "Sends your next message without a sound or notification",
            "default": False,
            "on_change": switched,
        },
        "persistState": {
            "type": "bool",
            "label": "Stay on between channels",
            "description": "Keeps the switch as it is when you change channel",
            "default": True,
        },
        "autoDisable": {
            "type": "bool",
            "label": "Turn off after one",
            "description": "Switches off again after one silent message, or stays on when this is off",
            "default": True,
        },
    },
)

# the channel the switch belongs to (persistState off), and the last silent message
state = {"channel": None, "nonce": None}


def on_request(req):
    post = NEW_POST.match(req.oncord_path)
    m = post or SEND_MESSAGE.match(req.oncord_path)
    if req.method != "POST" or not m or not (SETTINGS.store.silent or state["nonce"]):
        return
    body = json_body(req)
    message = body.get("message") if post and isinstance(body, dict) else body
    if not isinstance(message, dict):
        return  # e.g. a thread without a message
    nonce = message.get("nonce")
    if nonce is None or nonce != state["nonce"]:  # not the same one again
        if not SETTINGS.store.silent:
            return
        channel = m.group(1)
        if not SETTINGS.store.persistState:
            if state["channel"] is None:
                state["channel"] = channel
            elif state["channel"] != channel:  # another channel: off again
                SETTINGS.set("silent", False)
                return
        if not kept_on():
            SETTINGS.set("silent", False)
        state["nonce"] = nonce
    if not (message.get("flags") or 0) & SUPPRESS_NOTIFICATIONS:
        message["flags"] = (message.get("flags") or 0) | SUPPRESS_NOTIFICATIONS
        set_json_body(req, body)


def on_command(args):
    """A click on the icon native.c draws."""
    if args in ("on", "off"):
        SETTINGS.set("silent", args == "on")
