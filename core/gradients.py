# SPDX-License-Identifier: GPL-3.0-or-later
"""Gradients behind Discord: one for the whole window, and each part of it shows its own piece.

Every part keeps a colour of its own (the gradient's middle, a little lighter or darker), so it can be told apart and
there is something to see where the native side can't draw. native-palette.txt says which gradient belongs to it:
"@token<TAB>x y rrggbb@place rrggbb@place ...", see plugins/quick_css/native.gradient.c.
"""

import colorsys
import math
import re
from typing import NamedTuple

import colours
import readable
import shades

VARIABLE = "oncord-gradient"  # --oncord-gradient: linear-gradient(135deg, #0b2b33, #3b1f5e);
MOST = 6  # colours
_SIDES = {"top": (0, -1), "right": (1, 0), "bottom": (0, 1), "left": (-1, 0)}
_ANGLES = {(0, -1): 0, (1, -1): 45, (1, 0): 90, (1, 1): 135, (0, 1): 180, (-1, 1): 225, (-1, 0): 270, (-1, -1): 315}

# part of the window -> how much lighter than the gradient it is, in percentage points
STEPS = {
    **dict.fromkeys(("background-base-lowest", "channel-background-default", "app-frame-background"), -3),
    **dict.fromkeys(("background-base-lower", "chat-background"), 0),
    **dict.fromkeys(("background-base-low", "background-secondary-alt"), 2),
    **dict.fromkeys(("chat-background-default", "channeltextarea-background", "redesign-chat-input-background"), 3.5),
    **shades.AS_CHAT,
    **shades.OVER_CHAT,
}
LIGHT, DARK = ("f2f2f7", "bcbccb", "8fc1ff"), ("16161d", "4b4b5c", "0a4fb3")  # text, faded text, links
READABLE = (4.5, 3.0)  # contrast of the text and the faded text


class Slice(NamedTuple):
    """One part's gradient."""

    own: int  # the part's own colour, 0xRRGGBBAA
    angle: float
    stops: tuple  # ((0xRRGGBB, percent), ...)


def _split(text):
    """At the commas outside brackets."""
    return [p.strip() for p in re.split(r",(?![^()]*\))", text)]


def parse(value, parse_color):
    """(angle, ((0xRRGGBB, percent), ...)) of a CSS linear-gradient(), or None."""
    m = re.fullmatch(r"linear-gradient\((.*)\)", (value or "").strip(), re.I | re.S)
    if not m:
        return None
    parts, angle = _split(m.group(1)), 180.0
    if turn := re.fullmatch(r"([+-]?\d{1,6}(?:\.\d{1,6})?)(deg|turn)", parts[0], re.I):
        angle = float(turn.group(1)) * (360 if turn.group(2).lower() == "turn" else 1) % 360
        parts = parts[1:]
    elif re.match(r"to\s", parts[0], re.I):
        sides = parts.pop(0).lower().split()[1:]
        if not sides or any(s not in _SIDES for s in sides):
            return None
        angle = _ANGLES.get(tuple(sum(_SIDES[s][k] for s in sides) for k in (0, 1)))
    found = []
    for part in parts:
        m = re.fullmatch(r"(.*?)(?:\s+([+-]?\d{1,4}(?:\.\d{1,6})?)%)?", part, re.S)
        rgba = parse_color(m.group(1)) if m else None
        if rgba is None:
            return None
        found.append([rgba >> 8, None if m.group(2) is None else float(m.group(2))])
    return (angle, spread(found)) if angle is not None and 2 <= len(found) <= MOST else None


def spread(found):
    """Gives the colours without a place one, evenly between their neighbours, as CSS does."""
    if found[0][1] is None:
        found[0][1] = 0.0
    if found[-1][1] is None:
        found[-1][1] = 100.0
    placed = [i for i, (_rgb, at) in enumerate(found) if at is not None]
    for a, b in zip(placed, placed[1:], strict=False):
        found[b][1] = max(found[a][1], found[b][1])  # never back
        for i in range(a + 1, b):
            found[i][1] = found[a][1] + (found[b][1] - found[a][1]) * (i - a) / (b - a)
    return tuple((rgb, min(200.0, max(-100.0, at))) for rgb, at in found)


def _shaded(rgb, points):
    return shades.lighter(rgb << 8, points) >> 8


def _readable(rgb, dark, text, faded):
    """The colour, darker (or lighter, behind dark text) as far as needed to read the text on every part."""
    away = -1 if dark else 1
    ends = (min(STEPS.values()), max(STEPS.values()))
    for points in range(100):
        moved = _shaded(rgb, away * points)
        behind = [_shaded(moved, end) for end in ends]
        if all(
            shades.contrast(t, b) >= least for t, least in zip((text, faded), READABLE, strict=True) for b in behind
        ):
            break
    return moved


def middle(stops):
    """The colour halfway."""
    before = after = stops[0]
    for stop in stops:
        after = stop
        if stop[1] >= 50:
            break
        before = stop
    far = after[1] - before[1]
    share = min(1.0, max(0.0, (50 - before[1]) / far)) if far else 0.0
    return sum(round((before[0] >> k & 0xFF) * (1 - share) + (after[0] >> k & 0xFF) * share) << k for k in (16, 8, 0))


def layer(angle, stops, own=None):
    """The palette of a gradient: {token: its own colour, "@token": Slice}, and text that shows on it. own: colours
    the theme sets itself. Its text and links stay as they are."""
    own = own or {}
    if "text-default" in own:
        dark = shades.brightness(own["text-default"] >> 8) > 0.2
    else:
        dark = shades.contrast(middle(stops), 0xFFFFFF) >= shades.contrast(middle(stops), 0x111111)
    words = [int(code, 16) for code in (LIGHT if dark else DARK)]
    words[0] = own.get("text-default", words[0] << 8) >> 8
    words[1] = own.get("text-muted", words[1] << 8) >> 8
    stops = tuple((_readable(rgb, dark, words[0], words[1]), at) for rgb, at in stops)

    behind = [
        readable.over(_shaded(rgb, end), between)
        for rgb, _at in stops
        for end in (min(STEPS.values()), max(STEPS.values()))
        for between in (*readable.MESSAGE, readable.SELECTED)
    ]
    for k, (token, least) in enumerate((("text-default", 4.5), ("text-muted", 3.0), ("text-link", 4.5))):
        if token not in own:  # on a message with a colour of its own, too
            words[k] = readable.moved(words[k], behind, dark, least)

    out = {}
    for part, rgb in zip(("text", "faded", "links"), words, strict=True):
        out.update(dict.fromkeys(colours.PARTS[part][3], rgb << 8 | 255))
    out["text-brand"] = out["text-link"]  # links in Settings
    out.update({t: rgba for t, rgba in own.items() if t not in STEPS})
    own_colours, base = {}, middle(stops)
    taken = [rgb for rgb, _at in stops]
    for token, points in STEPS.items():
        if points not in own_colours:
            rgb = _shaded(base, points)
            # one that nothing else has: not another part (black and white have no darker or lighter), nor the
            # squares of the gradient's colours on the Themes page
            while rgb in own_colours.values() or rgb in taken:
                rgb += 1 if rgb & 0xFF < 0x80 else -1
            own_colours[points] = rgb
        solid = own_colours[points] << 8 | 0xFF
        out[token] = solid
        out["@" + token] = Slice(solid, angle, tuple((_shaded(rgb, points), at) for rgb, at in stops))
    return out


def lines(palette):
    """native-palette.txt's lines for the gradients, one for each colour. A part that has another colour by now (from
    a theme or a pick on top) has no gradient."""
    out, seen = [], set()
    for token in STEPS:
        piece = palette.get("@" + token)
        if piece and palette.get(token) == piece.own and piece.own not in seen:
            seen.add(piece.own)
            # a little off 45 degrees, where Phoenix's shader could go by a box's width or by its height
            turn = math.radians(piece.angle + 0.03)
            way = f"{math.sin(turn) * 10000:.0f} {-math.cos(turn) * 10000:.0f}"
            stops = " ".join(f"{rgb:06x}@{at * 10:.0f}" for rgb, at in piece.stops)
            out.append(f"@{token}\t{way} {stops}\n")
    return "".join(out)


# Ready-made ones for the Themes page: name -> (what the button says, angle, colours)
SETS = {
    "aurora": ("Aurora", 135, "0b3038 1f2c63 43206a"),
    "sunset": ("Sunset", 180, "2f1b4e 6a2549 7d3f2b"),
    "lagoon": ("Lagoon", 135, "0d2540 0e4d52"),
    "berry": ("Berry", 135, "251544 641f4c"),
    "ember": ("Ember", 180, "24131a 632a1b"),
    "meadow": ("Meadow", 135, "0f2d26 35501f"),
}
DIRECTIONS = {"180": "Down", "90": "Right", "135": "Down and right", "45": "Up and right"}
FEWEST, PICKS = 2, 4


def another(rgb):
    """A colour to go on with after this one: the next hue."""
    h, light, s = colorsys.rgb_to_hls(*((rgb >> at & 0xFF) / 255 for at in (16, 8, 0)))
    r, g, b = colorsys.hls_to_rgb((h + 0.12) % 1, light, max(s, 0.3))
    return round(r * 255) << 16 | round(g * 255) << 8 | round(b * 255)
