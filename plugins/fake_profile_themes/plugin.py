# SPDX-License-Identifier: GPL-3.0-or-later
"""Finds the colours some people put into their bio as invisible text, and gives their profile those colours.

The bio ends in a space and "[#primary,#accent]" in invisible "3y3" characters, each one U+E0000 + the ASCII character.
Your own profile is left alone: its editor is filled from the same data and could save the fake colours as real.
"""

import re

from oncord_api import define_settings, someone_else, walk

NAME = "FakeProfileThemes"
DESCRIPTION = "Shows the theme colours other people hide in their bio, without Nitro"
CATEGORY = "Profiles"

SETTINGS = define_settings(
    NAME,
    {
        "nitroFirst": {
            "type": "select",
            "label": "Which colours win",
            "description": "Whose colours show when a profile has both",
            "default": True,
            "options": [(True, "The Nitro ones"), (False, "The ones in the bio")],
        },
    },
)

FROM_HIDDEN = {0xE0000 + c: c for c in range(0x80)}
PROFILE = re.compile(r"^/users/(\d+)/profile$")
HEXDIGITS = set("0123456789abcdefABCDEF")


def _colour(text):
    """The int of "#" and 1-6 hex digits, else None."""
    if text.startswith("#") and 1 <= len(text) - 1 <= 6 and set(text[1:]) <= HEXDIGITS:
        return int(text[1:], 16)
    return None


def _bracket_pair(text):
    """The first "[#primary,#accent]" in text, as two ints, or None."""
    start = text.find("[")
    while start != -1:
        end = text.find("]", start)
        if end == -1:
            return None
        parts = text[start + 1 : end].split(",")
        cols = [_colour(p) for p in parts] if len(parts) == 2 else []
        if len(cols) == 2 and None not in cols:
            return cols
        start = text.find("[", start + 1)
    return None


def decode(bio):
    """The [#primary,#accent] hidden in a bio, as two ints, or None."""
    if not isinstance(bio, str):
        return None
    return _bracket_pair("".join(c for c in bio if ord(c) in FROM_HIDDEN).translate(FROM_HIDDEN))


def theme(d):
    bio = d.get("bio")
    if not isinstance(bio, str) or not d.keys() & {"theme_colors", "accent_color", "banner"}:
        return False
    fake = decode(bio)
    if not fake:
        return False
    if SETTINGS.store.nitroFirst and d.get("theme_colors"):
        return False
    if d.get("theme_colors") == fake:
        return False
    d["theme_colors"] = fake
    return True


def on_response(req, data):
    m = PROFILE.match(req.oncord_path)
    if m and someone_else(m.group(1)):
        return walk(data, theme)


def on_dispatch(event, data):
    if event in ("USER_PROFILE_UPDATE", "GUILD_MEMBER_PROFILE_UPDATE") and isinstance(data, dict):
        uid = (data.get("user") or {}).get("id") or data.get("user_id")
        return someone_else(uid) and walk(data, theme)
