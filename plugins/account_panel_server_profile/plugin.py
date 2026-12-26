# SPDX-License-Identifier: GPL-3.0-or-later
"""Opens your profile in the open server with a right click on your avatar or name at the bottom left. native.c does
it with Phoenix's own profile window; this half only tells it who you are."""

import chat_rows
from oncord_api import define_settings, my_id

NAME = "AccountPanelServerProfile"
DESCRIPTION = "Opens your profile in the open server when you right-click your account"
CATEGORY = "Profiles"
HOW = "Open a server, then right-click your avatar at the bottom left"
NATIVE = True
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "prioritizeServerProfile": {
            "type": "bool",
            "label": "Swap the clicks",
            "description": "Opens the server profile with a left click, and your usual card with a right click",
            "default": False,
        },
    },
)

FILE = chat_rows.ChatFile("account-panel")


def note(me):
    if me and FILE.option("me", me):
        FILE.write()


EVENTS = ("READY",)


def on_dispatch(event, data):
    if event == "READY" and isinstance(data, dict):
        note((data.get("user") or {}).get("id"))
    return False


def on_switch(on):
    if on:
        note(my_id())
