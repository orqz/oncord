# SPDX-License-Identifier: GPL-3.0-or-later
"""Keeps a middle click from pasting the primary selection."""

NAME = "NoMiddleClickPaste"
DESCRIPTION = "Stops the middle mouse button from pasting"
LABEL = "No Middle-Click Paste"
CATEGORY = "Chat"
NATIVE = True
RESTART_NEEDED = False
SYSTEMS = ("linux",)  # the others have no primary selection
