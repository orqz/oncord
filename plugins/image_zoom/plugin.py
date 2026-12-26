# SPDX-License-Identifier: GPL-3.0-or-later
"""A lens for the picture viewer. native.c paints it and sends "zoom size" when the mouse wheel changed them."""

from oncord_api import config, define_settings, save_config

NAME = "ImageZoom"
DESCRIPTION = "Shows a lens while you hold the mouse button on an open picture"
HOW = "The mouse wheel gets closer, with Shift the lens grows"
CATEGORY = "Chat"
NATIVE = True
RESTART_NEEDED = True

SETTINGS = define_settings(
    NAME,
    {
        "zoom": {
            "type": "number",
            "label": "Zoom",
            "description": "How many times bigger things are in the lens, from 1 to 50",
            "default": 2,
        },
        "size": {
            "type": "number",
            "label": "Size",
            "description": "How wide the lens is, from 50 to 1000",
            "default": 100,
        },
        "saveZoomValues": {
            "type": "bool",
            "label": "Remember changes",
            "description": "Keeps the zoom and size you scrolled to for the next picture",
            "default": True,
        },
        "invertScroll": {
            "type": "bool",
            "label": "Wheel up gets closer",
            "description": "Zooms in when you turn the wheel up, or down when this is off",
            "default": True,
        },
        "zoomSpeed": {
            "type": "number",
            "label": "Zoom speed",
            "description": "How much one step of the mouse wheel changes, from 0.1 to 5",
            "default": 0.5,
        },
        "square": {
            "type": "bool",
            "label": "Square lens",
            "description": "Gives the lens corners",
            "default": False,
        },
    },
)


def on_command(args):
    try:
        zoom, size = (float(x) for x in args.split())
    except ValueError:
        return
    if 1 <= zoom <= 50 and 50 <= size <= 1000:
        save_config(NAME, {**config(NAME), "zoom": round(zoom, 2), "size": round(size)})
