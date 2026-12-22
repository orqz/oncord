# SPDX-License-Identifier: GPL-3.0-or-later

import re

from oncord_api import block, define_settings, id_list

NAME = "SilentTyping"
DESCRIPTION = "Hides from others that you're typing"
CATEGORY = "Privacy"

SETTINGS = define_settings(
    NAME,
    {
        "showIcon": {
            "type": "bool",
            "label": "Show icon",
            "description": "A button to switch it on and off",
            "default": False,
            "hidden": True,
        },
        "contextMenu": {
            "type": "bool",
            "label": "Context menu",
            "description": "A switch in the message box's menu",
            "default": True,
            "hidden": True,
        },
        "isEnabled": {"type": "bool", "label": "Hide typing", "description": "Hides your typing", "default": True},
        "showTypingIn": {
            "type": "string",
            "label": "Show typing in",
            "description": "Channel IDs where your typing still shows, separated by commas",
            "default": "",
        },
    },
)

TYPING = re.compile(r"^/channels/(\d+)/typing$")
TRUE = ("true", "on", "yes", "enable", "1")
FALSE = ("false", "off", "no", "disable", "0")


def on_command(args):
    words = args.strip().lower().split()
    if words and words[0] in ("silenttype", "/silenttype"):
        words = words[1:]
    if len(words) > 1 or (words and words[0] not in TRUE + FALSE + ("toggle",)):
        return "Use `silenttyping silenttype [true|false]` (no value: toggle)."
    value = (not SETTINGS.store.isEnabled) if not words or words[0] == "toggle" else words[0] in TRUE
    SETTINGS.set("isEnabled", value)
    return "Typing is hidden now." if value else "Typing shows again."


def on_request(req):
    if req.method != "POST":
        return
    m = TYPING.match(req.oncord_path)
    if m and SETTINGS.store.isEnabled and m.group(1) not in id_list(SETTINGS.store.showTypingIn):
        return block(204)
