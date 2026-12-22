# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import clear_keys

NAME = "NoAvatarDecorations"
DESCRIPTION = "Hides the frames around other people's avatars"
CATEGORY = "Appearance"
ENABLED_BY_DEFAULT = False
KEYS = ("avatar_decoration_data",)


def on_dispatch(event, data):
    return clear_keys(data, KEYS)


on_resend = on_dispatch  # copies of messages that other plugins send again


def on_response(req, data):
    return clear_keys(data, KEYS)
