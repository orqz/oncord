# SPDX-License-Identifier: GPL-3.0-or-later

import re

from oncord_api import block, define_settings, id_list

NAME = "SilentTyping"
DESCRIPTION = "Hides from others that you're typing"
CATEGORY = "Privacy"

SETTINGS = define_settings(
    NAME,
    {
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


def on_request(req):
    if req.method != "POST":
        return
    m = TYPING.match(req.oncord_path)
    if m and SETTINGS.store.isEnabled and m.group(1) not in id_list(SETTINGS.store.showTypingIn):
        return block(204)
