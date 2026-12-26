# SPDX-License-Identifier: GPL-3.0-or-later
"""Raises the limit of the user and stream volume sliders from 200% to 400%. The media engine stops at 200%, so
native.c does the rest itself."""

NAME = "VolumeBooster"
DESCRIPTION = "Raises the volume of people and streams past 200%"
CATEGORY = "Voice"
NATIVE = True
RESTART_NEEDED = True
