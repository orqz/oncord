# SPDX-License-Identifier: GPL-3.0-or-later
"""Replaces display_name_styles, which holds Nitro's fonts, gradients and effects for names."""

from oncord_api import hide_fields

NAME = "NoDisplayNameStyles"
DESCRIPTION = "Shows other people's names in plain text"
CATEGORY = "Appearance"

# Discord's own font (gg sans) in the name's usual colour. For None Phoenix can keep the style it cached.
PLAIN = {"font_id": 11, "effect_id": 1, "colors": []}

on_dispatch, on_response = hide_fields("display_name_styles", empty=PLAIN)
on_resend = on_dispatch
