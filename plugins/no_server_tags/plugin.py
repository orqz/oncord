# SPDX-License-Identifier: GPL-3.0-or-later
"""Hides the tag next to a name, e.g. [BEAR]: the primary_guild field, or clan in older payloads."""

from oncord_api import hide_fields

NAME = "NoServerTags"
DESCRIPTION = "Hides the server tags next to other people's names"
CATEGORY = "Appearance"

# What Discord sends for someone who switched their tag off. For None Phoenix keeps the tag it cached.
NO_TAG = {"identity_guild_id": None, "identity_enabled": False, "tag": None, "badge": None}

on_dispatch, on_response = hide_fields("primary_guild", "clan", empty=NO_TAG)
on_resend = on_dispatch
