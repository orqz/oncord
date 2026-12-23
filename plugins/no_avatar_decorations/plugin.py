# SPDX-License-Identifier: GPL-3.0-or-later
"""Empties avatar_decoration_data in every user object, which hides the frames around avatars."""

from oncord_api import hide_fields

NAME = "NoAvatarDecorations"
DESCRIPTION = "Hides the frames around other people's avatars"
CATEGORY = "Appearance"

on_dispatch, on_response = hide_fields("avatar_decoration_data")
on_resend = on_dispatch
