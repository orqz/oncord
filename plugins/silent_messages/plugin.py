# SPDX-License-Identifier: GPL-3.0-or-later

import re

from oncord_api import SEND_MESSAGE, SUPPRESS_NOTIFICATIONS, define_settings, json_body, set_json_body

NAME = "SilentMessages"
DESCRIPTION = "Sends your messages without a notification"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
SETUP = "turn on Send silently in its settings"

NEW_POST = re.compile(r"^/channels/(\d+)/threads$")  # in a forum, with its first message inside

SETTINGS = define_settings(
    NAME,
    {
        "silent": {
            "type": "bool",
            "label": "Send silently",
            "description": "Sends your messages without a sound or notification",
            "default": False,
            "on_change": lambda _on: state.update(channel=None),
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
            "description": "Switches off again after one silent message",
            "default": False,
        },
    },
)

state = {"channel": None}


def set_toggle(on):
    SETTINGS.set("silent", on)


def status():
    if SETTINGS.store.silent:
        return "🔕 Next message goes out silently (@silent, no pings)."
    return "🔔 Messages ping as usual."


def on_command(args):
    word = args.strip().lower()
    if word in ("on", "enable", "true", "yes"):
        set_toggle(True)
    elif word in ("off", "disable", "false", "no"):
        set_toggle(False)
    elif word == "toggle":
        set_toggle(not SETTINGS.store.silent)
    elif word not in ("status", "state"):
        return "Use `silentmessages on`, `silentmessages off`, `silentmessages toggle` or `silentmessages status`."
    return status()


def on_request(req):
    post = NEW_POST.match(req.oncord_path)
    m = post or SEND_MESSAGE.match(req.oncord_path)
    if req.method != "POST" or not m or not SETTINGS.store.silent:
        return
    body = json_body(req)
    message = body.get("message") if post and isinstance(body, dict) else body
    if post and not isinstance(message, dict):
        return
    channel = m.group(1)
    if not SETTINGS.store.persistState:
        if state["channel"] is None:
            state["channel"] = channel
        elif state["channel"] != channel:  # another channel: off again
            set_toggle(False)
            return
    if SETTINGS.store.autoDisable:
        set_toggle(False)
    if isinstance(message, dict) and not (message.get("flags") or 0) & SUPPRESS_NOTIFICATIONS:
        message["flags"] = (message.get("flags") or 0) | SUPPRESS_NOTIFICATIONS
        set_json_body(req, body)
