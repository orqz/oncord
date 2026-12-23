# SPDX-License-Identifier: GPL-3.0-or-later
"""Removes Nitro profile themes and effects from everyone's profile but yours.

Without theme colours Phoenix takes the card's colours from the profile's banner. Those profiles get a grey theme
instead, which gives a dark grey card and keeps the banner.
"""

import re

from oncord_api import my_id

NAME = "NoProfileThemes"
DESCRIPTION = "Hides the colours and effects of other people's profiles"
CATEGORY = "Profiles"

PROFILE = re.compile(r"^/users/(\d+)/profile$")
KEYS = ("theme_colors", "profile_effect", "popout_animation_particle_type", "emoji")
EFFECT = 3  # the type of a profile effect in a profile's list of collectibles

# Phoenix draws the card about 0.4 times as bright as its theme: this gives #27282c, the plain card is
# #383a40. A lighter grey such as #8b909f counts as a light theme and gives a light card (2.0.101989,
# Windows).
GREY = 0x61646E


def has_banner(data):
    return any(
        isinstance(data.get(k), dict) and data[k].get("banner")
        for k in ("user", "user_profile", "guild_member", "guild_member_profile")
    )


def clear(p):
    changed = False
    for k in KEYS:
        if isinstance(p, dict) and p.get(k) is not None:
            p[k] = None
            changed = True
    items = p.get("collectibles") if isinstance(p, dict) else None
    if isinstance(items, list):
        p["collectibles"] = [c for c in items if not (isinstance(c, dict) and c.get("type") == EFFECT)]
        changed |= len(p["collectibles"]) < len(items)
    return changed


def on_response(req, data):
    m = PROFILE.match(req.oncord_path)
    if not m or m.group(1) == my_id() or not isinstance(data, dict):
        return False
    changed = clear(data.get("user_profile"))
    changed |= clear(data.get("guild_member_profile"))
    if has_banner(data):
        for k in ("user_profile", "guild_member_profile"):
            if isinstance(data.get(k), dict):
                data[k]["theme_colors"] = [GREY, GREY]
                changed = True
    return changed
