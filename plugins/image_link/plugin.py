# SPDX-License-Identifier: GPL-3.0-or-later
"""Keeps a picture's link visible in the message text.
native.c does it: the message stays as it is, so copying, replying and editing work with the real text."""

NAME = "ImageLink"
DESCRIPTION = "Keeps the link of a picture visible when it's the whole message"
CATEGORY = "Chat"
NATIVE = True
RESTART_NEEDED = True
