# SPDX-License-Identifier: GPL-3.0-or-later
"""Empties display_name_styles, which holds Nitro's fonts, gradients and effects for names."""

from oncord_api import hide_fields

NAME = "NoDisplayNameStyles"
DESCRIPTION = "Shows other people's names in plain text"
CATEGORY = "Appearance"

on_dispatch, on_response = hide_fields("display_name_styles")
on_resend = on_dispatch
