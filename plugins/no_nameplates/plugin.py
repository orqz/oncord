# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import clear_keys

NAME = "NoNameplates"
DESCRIPTION = "Hides the pictures behind other people's names in the lists"
CATEGORY = "Appearance"
ENABLED_BY_DEFAULT = False
KEYS = ("collectibles",)


def on_dispatch(event, data):
    return clear_keys(data, KEYS)


on_resend = on_dispatch  # messages other plugins send again


def on_response(req, data):
    return clear_keys(data, KEYS)
