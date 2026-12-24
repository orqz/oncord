# SPDX-License-Identifier: GPL-3.0-or-later
"""Lighter and darker colours, and what can be read on what. 0xRRGGBB, or 0xRRGGBBAA where it says so."""

import colorsys

_SOLID = 0xFF


def brightness(rgb):
    """0 (black) to 1 (white), as the eye sees it."""
    weights = ((16, 0.2126), (8, 0.7152), (0, 0.0722))
    return sum(w * ((rgb >> at & 0xFF) / 255) ** 2.2 for at, w in weights)


def contrast(a, b):
    """1 (the same) to 21 (black on white)."""
    a, b = sorted((brightness(a), brightness(b)))
    return (b + 0.05) / (a + 0.05)


# What Phoenix draws on top of the chat: token -> how much lighter it is, in percentage points (HSL)
OVER_CHAT = {
    "background-surface-high": 4,  # the emoji, sticker and GIF window, profiles, the inbox, threads, embeds, tooltips
    "modal-background": 4,  # dialogs, the quick switcher
    "modal-footer-background": 4,
    "card-background-default": 4,
    "embed-background": 4,
    "embed-background-alternate": 4,
    "chat-banner-bg": 4,
    "bg-surface-raised": 4,
    "redesign-input-control-active-bg": 4,
    "share-chat-input-background": 4,
    "tab-bar-background": 4,
    "voice-channel-user-limit-background": 4,
    "polls-normal-image-background": 4,
    "background-surface-higher": 5.5,  # menus, the messages in the inbox
    "background-surface-highest": 7,
    "custom-status-bubble-bg": 7,
    "user-profile-overlay-background": 7,  # the boxes in a profile
    "user-profile-toolbar-background": 7,
    "user-profile-activity-toolbar-background": 7,
}
# the same for what goes with the chat itself, also where popups have a colour of their own
AS_CHAT = {
    "panel-bg": 0,
    "standalone-channel-content-background": 0,
    "home-background": 0,
    "user-profile-note-background-focus": 0,
    "input-background-default": -3,  # search and text fields, except the chat bar
}
CHAT, POPUPS = "background-base-lower", "background-surface-high"


def lighter(rgba, points):
    """The colour with its lightness (HSL) moved by that many percentage points, opaque."""
    h, light, s = colorsys.rgb_to_hls(*((rgba >> at & 0xFF) / 255 for at in (24, 16, 8)))
    rgb = colorsys.hls_to_rgb(h, max(0.0, min(1.0, light + points / 100)), s)
    return sum(round(c * 255) << at for c, at in zip(rgb, (24, 16, 8), strict=True)) | _SOLID


def fill_in(colours, over=OVER_CHAT):
    """Gives the parts drawn on top of the chat colours that go with the chat's, where `colours` has none:
    most themes only set the chat, the lists and the text, and Discord's own grey would show in between."""
    base, less = CHAT, 0
    if over is OVER_CHAT:
        fill_in(colours, AS_CHAT)
        if POPUPS in colours:  # it has one for popups: the others go with that
            base, less = POPUPS, OVER_CHAT[POPUPS]
    if colours.get(base, 0) & 0xFF >= 0x80:  # not see-through
        made = {token: lighter(colours[base], points - less) for token, points in over.items()}
        colours.update({token: rgba for token, rgba in made.items() if token not in colours})
    return colours
