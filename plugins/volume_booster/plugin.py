# SPDX-License-Identifier: GPL-3.0-or-later
"""Raises the limit of the user and stream volume sliders from 200% to 400%.
native.c does the part above 200% itself: the media engine stops there. core/volumes.py sends Discord 200%
instead."""

NAME = "VolumeBooster"
DESCRIPTION = "Raises the volume of people and streams past 200%"
CATEGORY = "Voice"
NATIVE = True
RESTART_NEEDED = True
