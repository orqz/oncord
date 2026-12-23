# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows oncord's own notices as banners inside Discord, on the sign-in screen too. core/oncord_native.py
hands them to native.c in native-notices.txt; where that can't draw, core/notices.py shows a system
notification."""

NAME = "InAppNotices"
DESCRIPTION = "Shows oncord's notices as banners inside Discord"
LABEL = "In-App Notices"
CATEGORY = "Utility"
ENABLED_BY_DEFAULT = True
NATIVE = True
RESTART_NEEDED = False
