# SPDX-License-Identifier: GPL-3.0-or-later
"""Leaves custom emojis out of the ':' suggestions in the chat bar.
Phoenix's suggestions don't say which server an emoji is from, so keeping only the current server's isn't
possible."""

NAME = "NoServerEmojis"
DESCRIPTION = "Leaves custom emojis out of the suggestions while you type"
CATEGORY = "Chat"
NATIVE = True
RESTART_NEEDED = False
