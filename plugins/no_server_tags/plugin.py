# SPDX-License-Identifier: GPL-3.0-or-later
"""Hides the tag next to a name: the primary_guild field, or clan in older payloads. The line above a reply shows the
tag that Phoenix stored with the message, so native.c leaves it out there."""

import chat_rows
from oncord_api import hide_fields, my_id

NAME = "NoServerTags"
DESCRIPTION = "Hides the server tags next to other people's names"
CATEGORY = "Appearance"
NATIVE = True
PARTLY_NATIVE = True
RESTART_NEEDED = False

# as for someone who switched their tag off. For None Phoenix keeps the tag it cached
NO_TAG = {"identity_guild_id": None, "identity_enabled": False, "tag": None, "badge": None}
FILE = chat_rows.ChatFile("no-server-tags")

on_resend, on_response = hide_fields("primary_guild", "clan", empty=NO_TAG)


def note(me):
    if me and FILE.option("me", me):
        FILE.write()


def on_dispatch(event, data):
    if event == "READY" and isinstance(data, dict):
        note((data.get("user") or {}).get("id"))
    return on_resend(event, data)


def on_switch(on):
    if on:
        note(my_id())
