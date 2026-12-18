import re

from oncord_api import my_id

NAME = "NoProfileThemes"
DESCRIPTION = "Hide profile colour themes and profile effects"
ENABLED_BY_DEFAULT = False

PROFILE = re.compile(r"^/users/(\d+)/profile$")
KEYS = ("theme_colors", "profile_effect", "popout_animation_particle_type", "emoji")


def clear(p):
    changed = False
    for k in KEYS:
        if isinstance(p, dict) and p.get(k) is not None:
            p[k] = None
            changed = True
    return changed


def on_response(req, data):
    m = PROFILE.match(req.oncord_path)
    if not m or m.group(1) == my_id() or not isinstance(data, dict):
        return False
    changed = clear(data.get("user_profile"))
    changed |= clear(data.get("guild_member_profile"))
    return changed
