# SPDX-License-Identifier: GPL-3.0-or-later
"""Rounds relative times down, so 7.6 years ago is "7 years ago"."""

NAME = "DontRoundMyTimestamps"
DESCRIPTION = "Counts only whole units in relative times, so 7.6 years is 7 and not 8"
LABEL = "Don't Round My Timestamps"
CATEGORY = "Appearance"
NATIVE = True
RESTART_NEEDED = True
