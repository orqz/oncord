# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import clear_keys

NAME = "NoDisplayNameStyles"
DESCRIPTION = "Shows other people's names in plain text"
CATEGORY = "Appearance"
ENABLED_BY_DEFAULT = False
KEYS = ("display_name_styles",)


def on_dispatch(event, data):
    return clear_keys(data, KEYS)


on_resend = on_dispatch  # copies of messages that other plugins send again


def on_response(req, data):
    return clear_keys(data, KEYS)
