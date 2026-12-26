# SPDX-License-Identifier: GPL-3.0-or-later
"""Keeps "x is typing" of yours from Discord: the POST is answered here with 204, as Discord would."""

import re

from oncord_api import SlashCommand, block, define_settings, id_list, slash_option

NAME = "SilentTyping"
DESCRIPTION = "Hides from others that you're typing"
HOW = None
CATEGORY = "Privacy"
NATIVE = True
PARTLY_NATIVE = True
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "isEnabled": {"type": "bool", "label": "Hide typing", "description": "Hides your typing", "default": True},
        "showIcon": {
            "type": "bool",
            "label": "Show it in the chat bar",
            "description": "Shows a keyboard you click to switch",
            "default": True,
        },
        "showTypingIn": {
            "type": "string",
            "label": "Show typing in",
            "description": "Channel IDs where your typing still shows, separated by commas",
            "default": "",
        },
    },
)

TYPING = re.compile(r"^/channels/(\d+)/typing$")


def on_request(req):
    if req.method != "POST":
        return
    m = TYPING.match(req.oncord_path)
    if m and SETTINGS.store.isEnabled and m.group(1) not in id_list(SETTINGS.store.showTypingIn):
        return block(204)


def on_command(args):
    if args in ("on", "off"):
        SETTINGS.set("isEnabled", args == "on")


def silenttype(_channel_id, values):
    SETTINGS.set("isEnabled", bool(values.get("value", not SETTINGS.store.isEnabled)))
    return "Your typing is hidden now." if SETTINGS.store.isEnabled else "Others see again when you type."


def slash_commands():
    value = slash_option("value", "True or false. Without it, the other way round", "switch")
    return [SlashCommand("silenttype", "Hides your typing, or shows it again", silenttype, [value])]
