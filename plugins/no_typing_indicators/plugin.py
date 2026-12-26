# SPDX-License-Identifier: GPL-3.0-or-later
"""Drops TYPING_START events, so Phoenix never says that someone is typing."""

from oncord_api import DROP

NAME = "NoTypingIndicators"
DESCRIPTION = "Hides who is typing"
CATEGORY = "Chat"


EVENTS = ("TYPING_START",)


def on_dispatch(event, data):
    if event == "TYPING_START":
        return DROP
