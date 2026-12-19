import re

from oncord_api import define_settings, walk

NAME = "FakeProfileThemes"
DESCRIPTION = "Allows profile theming by hiding the colors in your bio thanks to invisible 3y3 encoding"
ENABLED_BY_DEFAULT = False

SETTINGS = define_settings(NAME, {
    "nitroFirst": {"type": "select", "label": "Nitro first",
                   "description": "Default color source if both are present",
                   "default": True, "options": [(True, "Nitro colors"), (False, "Fake colors")]},
})

DECODE = re.compile(r"\[#([a-fA-F0-9]{1,6}),#([a-fA-F0-9]{1,6})\]")
HEX = re.compile(r"#?([a-fA-F0-9]{1,6})")


def decode(bio):
    if not isinstance(bio, str):
        return None
    hidden = "".join(chr(ord(c) - 0xE0000) for c in bio if 0xE0000 <= ord(c) <= 0xE007F)
    m = DECODE.search(hidden)
    return [int(m.group(1), 16), int(m.group(2), 16)] if m else None


def encode(colours):
    if isinstance(colours, str):
        message = colours
    else:
        primary, accent = colours
        message = "[#{:06x},#{:06x}]".format(primary, accent)
    return " " + "".join(chr(0xE0000 + ord(c)) for c in message if 0x20 <= ord(c) <= 0x7F)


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
    if "/profile" in req.oncord_path:
        return walk(data, theme)


def on_dispatch(event, data):
    if event in ("USER_PROFILE_UPDATE", "GUILD_MEMBER_PROFILE_UPDATE"):
        return walk(data, theme)


def on_command(args):
    words = args.split()
    if words and words[0].lower() == "make":
        cols = [HEX.fullmatch(w) for w in words[1:]]
        if len(cols) == 2 and all(cols):
            return ("Copy everything between the arrows (it's invisible) and paste it at the end of your bio:\n"
                    "→{}←".format(encode([int(c.group(1), 16) for c in cols])))
        return "Use `fakeprofilethemes make #primary #accent`, e.g. `#ff0000 #00ff00`."
    return None
