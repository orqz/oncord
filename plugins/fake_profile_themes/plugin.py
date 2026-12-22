# SPDX-License-Identifier: GPL-3.0-or-later

import re

from oncord_api import define_settings, someone_else, walk

NAME = "FakeProfileThemes"
DESCRIPTION = "Shows the theme colours other people hide in their bio, without Nitro"
CATEGORY = "Profiles"
ENABLED_BY_DEFAULT = False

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

TO_HIDDEN = {c: 0xE0000 + c for c in range(0x80)}
FROM_HIDDEN = {hidden: c for c, hidden in TO_HIDDEN.items()}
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


HEX = re.compile(r"#?([a-fA-F0-9]{1,6})")


def decode(bio):
    """The [#primary,#accent] hidden in a bio, as two ints, or None."""
    if not isinstance(bio, str):
        return None
    return _bracket_pair("".join(c for c in bio if ord(c) in FROM_HIDDEN).translate(FROM_HIDDEN))


def encode(text):
    return " " + text.translate(TO_HIDDEN)


def hide_colours(primary, accent):
    return encode(f"[#{primary:06x},#{accent:06x}]")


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


def on_command(args):
    words = args.split()
    if words and words[0].lower() == "make":
        cols = [HEX.fullmatch(w) for w in words[1:]]
        if len(cols) == 2 and all(cols):
            return f"Copy everything between the arrows (it's invisible) and paste it at the end of your bio:\n→{hide_colours(*(int(c.group(1), 16) for c in cols))}←"
        return "Use `fakeprofilethemes make #primary #accent`, e.g. `#ff0000 #00ff00`."
    return None
