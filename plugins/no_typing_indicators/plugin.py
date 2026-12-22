# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import DROP

NAME = "NoTypingIndicators"
DESCRIPTION = "Hides who is typing"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False


def on_dispatch(event, data):
    if event == "TYPING_START":
        return DROP
