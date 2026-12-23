# SPDX-License-Identifier: GPL-3.0-or-later
"""Keeps the activity badge (voice, streams, stages, activities) on a muted server's icon.
native.c patches Phoenix when it starts, so a switch needs a restart."""

NAME = "MutedServersActivityBadge"
DESCRIPTION = "Shows the voice and event badges of muted servers too"
CATEGORY = "Servers & Members"
NATIVE = True
RESTART_NEEDED = True
