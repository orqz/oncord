# SPDX-License-Identifier: GPL-3.0-or-later
"""Tints Discord's surfaces with one base colour.

The base is the chat background; the other surfaces shift its lightness by STEPS. The colours are a layer in
oncord_api.palette_layers, which QuickCSS merges also while it is off.
"""

import colorsys
import re

import shades

import oncord_api
from oncord_api import define_settings

NAME = "ClientTheme"
DESCRIPTION = "Tints Discord's backgrounds with a colour you pick"
DOCS_NOTE = "With a Nitro gradient theme on, only panels, fields and borders are tinted"
SETUP = "pick a colour in its settings"
CATEGORY = "Appearance"
RESTART_NEEDED = False

DEFAULT_COLOR = "313338"  # the classic dark chat grey, so the default looks like stock dark

SETTINGS = define_settings(
    NAME,
    {
        "color": {
            "label": "Colour",
            "type": "color",
            "description": "The other backgrounds are lighter and darker shades of it",
            "default": DEFAULT_COLOR,
        },
    },
)

# token -> lightness step from the base, in percentage points (HSL)
STEPS = {
    "chat-background": 0.0,
    "chat-background-default": 0.0,
    "background-base-low": 0.0,
    "background-secondary-alt": -1.5,
    "channel-background-default": -2.5,
    "background-base-lower": -2.5,
    "panel-bg": -2.5,
    "app-frame-background": -7.0,
    "background-base-lowest": -7.0,
    "card-background-default": 1.5,
    "modal-background": 2.0,
    "input-background-default": 2.5,
    "background-surface-high": 3.0,
    "bg-surface-raised": 3.0,
    "background-surface-higher": 5.0,
    "background-surface-highest": 7.0,
    "border-subtle": 5.0,
    "border-muted": 7.0,
    "border-normal": 10.0,
    "border-strong": 14.0,
}


def parse_base(text):
    """'313338', '#313338' or '#abc' -> (r, g, b) in 0..1, or None."""
    m = re.fullmatch(r"#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})", text.strip())
    if not m:
        return None
    h = m.group(1)
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))


def palette_for(base):
    """The base colour (text) -> {token: 0xRRGGBBAA}; {} if it isn't a colour."""
    rgb = parse_base(base)
    if rgb is None:
        return {}
    h, light, s = colorsys.rgb_to_hls(*rgb)
    out = {}
    for token, step in STEPS.items():
        r, g, b = colorsys.hls_to_rgb(h, max(0.0, min(1.0, light + step / 100)), s)
        out[token] = round(r * 255) << 24 | round(g * 255) << 16 | round(b * 255) << 8 | 0xFF
    return shades.fill_in(out)


def colors():
    return palette_for(SETTINGS.get("color"))


oncord_api.palette_layers[NAME] = colors
