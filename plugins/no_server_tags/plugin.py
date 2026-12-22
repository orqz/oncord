# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import clear_keys

NAME = "NoServerTags"
DESCRIPTION = "Hides the server tags next to other people's names"
CATEGORY = "Appearance"
ENABLED_BY_DEFAULT = False
KEYS = ("primary_guild", "clan")


def on_dispatch(event, data):
    return clear_keys(data, KEYS)


on_resend = on_dispatch  # messages other plugins send again


def on_response(req, data):
    return clear_keys(data, KEYS)
