# SPDX-License-Identifier: GPL-3.0-or-later
"""Adds plugins' message menu entries to the menu of a search result. Phoenix's own reply, edit and the like need the
channel's open chat, so they stay out."""

NAME = "FullSearchContext"
DESCRIPTION = "Adds the plugins' message menu entries to search results' menus too"
SETUP = "switch on a plugin that adds to message menus"
CATEGORY = "Chat"
NATIVE = True
RESTART_NEEDED = False
