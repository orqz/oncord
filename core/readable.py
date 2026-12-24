# SPDX-License-Identifier: GPL-3.0-or-later
"""Text that can be read on a theme's colours: mentions, code, reactions, warnings and so on.

Most themes set only the backgrounds and the plain text. The rest would be made for the look that is on in Discord, so a
dark theme in light mode got dark blue mentions on dark blue. Here they go with the theme's own chat: Discord's colours
for dark or light, moved as far as it takes to read them on every background they can be on.
"""

import colorsys

from shades import CHAT, OVER_CHAT, brightness, contrast

LISTS = ("background-base-lowest", "background-base-low")
BEHIND = (CHAT, "chat-background-default", "input-background-default", *OVER_CHAT)

# see-through colours that lie between the chat and a text
HOVER, SELECTED = 0x97979F1F, 0x97979F3D
MENTIONED, HIGHLIGHTED, AUTOMOD = 0xF8A3001F, 0x5865F233, 0xF6777414
MESSAGE = (0, HOVER, MENTIONED, HIGHLIGHTED, AUTOMOD)
WORDS, SMALL = 4.5, 3.0  # contrast of what is read, and of icons and faded text

CODE = "background-code"
# (on dark, on light, contrast, what lies between, tokens)
TEXTS = [
    ("efeff1", "2e2e34", WORDS, SELECTED, "text-default"),
    ("fbfbfb", "28282d", WORDS, SELECTED, "text-strong icon-strong input-text-default redesign-channel-name-text"),
    ("fbfbfb", "28282d", WORDS, SELECTED, "interactive-text-{active,hover} interactive-icon-{active,hover}"),
    ("fbfbfb", "28282d", WORDS, SELECTED, "control-secondary-text-{default,hover,active}"),
    ("fbfbfb", "28282d", WORDS, SELECTED, "control-secondary-icon-{default,hover,active}"),
    ("fbfbfb", "28282d", WORDS, SELECTED, "control-icon-only-icon-{hover,active}"),
    ("abacb2", "595a63", SMALL, SELECTED, "text-subtle icon-subtle interactive-text-default interactive-icon-default"),
    ("abacb2", "595a63", SMALL, SELECTED, "control-icon-only-icon-default input-placeholder-text-default"),
    ("96979e", "6c6d76", SMALL, 0, "text-muted icon-muted chat-text-muted channel-text-area-placeholder"),
    ("81828a", "666770", SMALL, HOVER, "channels-default channel-icon redesign-channel-name-muted-text"),
    ("4d96ee", "006dd4", WORDS, 0, "text-link icon-link"),
    ("a9bbff", "2e3c88", WORDS, ("mention-background", 0x5865F23D), "mention-foreground"),
    ("b9c8ff", "273478", WORDS, ("reaction-background-reacted-default", 0x5865F23D), "reaction-text-reacted-default"),
    ("abacb2", "595a63", SMALL, SELECTED, "reaction-text-default"),
    ("fbfbfb", "28282d", WORDS, SELECTED, "reaction-text-active reaction-text-hover"),
    ("f87e7a", "b92733", SMALL, 0, "text-feedback-critical icon-feedback-critical border-feedback-critical"),
    ("f87e7a", "b92733", SMALL, 0, "text-voice-disconnected icon-voice-disconnected input-border-error-default"),
    ("f87e7a", "b92733", WORDS, HOVER, "control-critical-secondary-text-{default,hover,active}"),
    ("f87e7a", "b92733", SMALL, HOVER, "control-critical-secondary-icon-{default,hover,active}"),
    ("66a5f3", "0361bc", SMALL, 0, "text-feedback-info icon-feedback-info border-feedback-info"),
    ("5eb479", "01713a", SMALL, 0, "text-feedback-positive icon-feedback-positive border-feedback-positive"),
    ("ea9800", "945300", SMALL, 0, "text-feedback-warning icon-feedback-warning border-feedback-warning"),
    ("53ad71", "01783e", SMALL, 0, "text-voice-connected icon-voice-connected"),
    ("3d9e60", "269153", SMALL, 0, "text-voice-speaking icon-voice-speaking"),
    ("3d9e60", "01783e", SMALL, 0, "text-status-online"),
    ("dc4247", "d22d39", SMALL, 0, "text-status-dnd"),
    ("ffcb6e", "945300", SMALL, 0, "text-status-idle"),
    ("9d9ea5", "5f606a", SMALL, 0, "text-status-offline"),
    ("798df9", "525fe0", SMALL, 0, "text-brand icon-brand control-brand-foreground control-brand-foreground-new"),
    ("e4e4e6", "36373e", WORDS, CODE, "text-code text-code-variable"),
    ("999aa1", "696a73", WORDS, CODE, "text-code-comment"),
    ("82b7f8", "0158ab", WORDS, CODE, "text-code-{attribute,bullet,link,namespace}"),
    ("9db0ff", "404eb1", WORDS, CODE, "text-code-title"),
    ("63c1ca", "00636e", WORDS, CODE, "text-code-property"),
    ("73c48b", "006734", WORDS, CODE, "text-code-{string,regexp}"),
    ("f49f00", "884800", WORDS, CODE, "text-code-{builtin,decorator}"),
    ("efa275", "963b03", WORDS, CODE, "text-code-number"),
    ("ff9691", "a9232e", WORDS, CODE, "text-code-{keyword,section,error}"),
    ("ffaba6", "971d28", WORDS, CODE, "text-code-operator"),
    ("ff8be2", "9b277e", WORDS, CODE, "text-code-{escape,tag,type}"),
    ("7ac991", "005f30", WORDS, 0x0085451F, "text-code-addition"),
    ("ff9691", "9e1f2a", WORDS, 0xD22D391F, "text-code-deletion"),
    ("efeff1", "2e2e34", WORDS, SELECTED, "icon-default input-text-error-default redesign-button-tertiary-text"),
    ("efeff1", "2e2e34", WORDS, SELECTED, "togglebutton-icon-{default,hover,active,selected,selected-hover}"),
    ("efeff1", "2e2e34", WORDS, SELECTED, "togglebutton-icon-only-icon-{default,hover,active,selected,selected-hover}"),
    ("fbfbfb", "28282d", WORDS, SELECTED, "tab-label-text-focused tablerow-icon-color-default tabs-indicator-overlay"),
    ("fbfbfb", "28282d", WORDS, SELECTED, "user-profile-about-me-heading-text button-outline-primary-text"),
    ("fbfbfb", "28282d", WORDS, SELECTED, "chat-input-action-icon-active-tint"),
    ("abacb2", "595a63", SMALL, SELECTED, "input-icon-default chat-input-icon-default-tint tab-label-text-default"),
    ("abacb2", "595a63", SMALL, SELECTED, "chat-input-action-button-icon-default-tint voice-channel-user-limit-icon"),
    ("abacb2", "595a63", SMALL, SELECTED, "voice-channel-user-limit-text messages-item-channel-text-default"),
    ("96979e", "41424a", SMALL, 0, "textbox-markdown-syntax"),
]
# (on dark, on light, token) of what isn't text but has to go with it
REST = [
    (0x6C6D7629, 0xEBECEDFF, "spoiler-revealed-background"),
    (0x666770FF, 0x8F9097FF, "spoiler-hidden-background"),
    (0x84858DFF, 0x70717AFF, "spoiler-hidden-background-hover"),
    (0x4F505AFF, 0xC9CACEFF, "interactive-muted"),
    (0xFFFFFFFF, 0x62636DFF, "switch-thumb-background-default"),
    (0x2F3035FF, 0xFFFFFFFF, "switch-thumb-icon-default"),
    (0x97979F33, 0x00000029, "switch-border-default"),
    (0x97979F66, 0x00000070, "switch-border-hover"),
    (0x666770FF, 0x8F9097FF, "scrollbar-auto-thumb"),
    (0x5F606AFF, 0x8B8C94FF, "scrollbar-thin-thumb"),
]


def _names(text):
    for word in text.split():
        start, brace, rest = word.partition("{")
        yield from [start + end for end in rest.rstrip("}").split(",")] if brace else [word]


TEXTS = [(int(d, 16), int(li, 16), least, mid, tuple(_names(names))) for d, li, least, mid, names in TEXTS]


def over(rgb, rgba):
    """0xRRGGBB with a see-through 0xRRGGBBAA on it."""
    part = (rgba & 0xFF) / 255
    return sum(round((rgba >> k + 8 & 0xFF) * part + (rgb >> k & 0xFF) * (1 - part)) << k for k in (16, 8, 0))


def moved(rgb, behind, dark, least):
    """The colour, lighter (or darker, on light) until its contrast to all of `behind` is enough."""
    # only the lightest can be too close on dark, the darkest on light
    near = (max if dark else min)(behind, key=brightness)
    h, light, s = colorsys.rgb_to_hls(*((rgb >> k & 0xFF) / 255 for k in (16, 8, 0)))
    for points in range(101):
        if contrast(rgb, near) >= least:
            break
        r, g, b = colorsys.hls_to_rgb(h, min(1.0, max(0.0, light + (points if dark else -points) / 100)), s)
        rgb = round(r * 255) << 16 | round(g * 255) << 8 | round(b * 255)
    return rgb


def _goes_with_light(rgb):
    return contrast(rgb, 0xFFFFFF) >= contrast(rgb, 0x111111)


def _backgrounds(palette, dark):
    """The colours of the chat, the lists and what is drawn over the chat, with a gradient all of them. A part that is
    light where the chat is dark has no text that shows on both: it doesn't count."""
    out = {palette[CHAT] >> 8}
    for token in (*BEHIND, *LISTS):
        piece = palette.get("@" + token)
        if piece and piece.own == palette.get(token):
            out.update(rgb for rgb, _at in piece.stops)
        elif palette.get(token, 0) & 0xFF >= 0x80 and _goes_with_light(palette[token] >> 8) == dark:
            out.add(palette[token] >> 8)
    return out


def is_dark(palette):
    """Does the palette go with light text?"""
    if "text-default" in palette:
        return brightness(palette["text-default"] >> 8) > 0.2
    return _goes_with_light(palette[CHAT] >> 8)


def fill_in(palette):
    """Gives the texts the palette doesn't set colours that can be read on it. Without a chat colour of its own
    everything is as Discord made it."""
    if palette.get(CHAT, 0) & 0xFF < 0x80:
        return palette
    dark = is_dark(palette)
    plain, on = _backgrounds(palette, dark), {}
    for for_dark, for_light, least, mid, tokens in TEXTS:
        missing = [t for t in tokens if t not in palette]
        if not missing:
            continue
        if mid not in on:
            between = mid
            if mid == CODE:
                between = palette.get(CODE, 0x5865F214)
            elif isinstance(mid, tuple):
                between = palette.get(*mid)
            on[mid] = {over(over(rgb, message), between) for rgb in plain for message in MESSAGE}
        rgb = moved(for_dark if dark else for_light, on[mid], dark, least)
        palette.update(dict.fromkeys(missing, rgb << 8 | 0xFF))
    for for_dark, for_light, token in REST:
        palette.setdefault(token, for_dark if dark else for_light)
    return palette
