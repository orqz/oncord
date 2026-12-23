# SPDX-License-Identifier: GPL-3.0-or-later
"""Hides how many friend requests are waiting.
Message requests keep their count, because Phoenix hides their row without it."""

NAME = "NoPendingCount"
DESCRIPTION = "Removes the badge for waiting friend requests"
CATEGORY = "Appearance"
NATIVE = True
RESTART_NEEDED = True
