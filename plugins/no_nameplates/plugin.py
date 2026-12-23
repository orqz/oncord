# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import hide_fields

NAME = "NoNameplates"
DESCRIPTION = "Hides the pictures behind other people's names in the lists"
CATEGORY = "Appearance"

on_dispatch, on_response = hide_fields("collectibles")
on_resend = on_dispatch
