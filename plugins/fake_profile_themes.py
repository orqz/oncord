import re

from oncord_api import walk

NAME = "FakeProfileThemes"
DESCRIPTION = "Show the profile colours Vencord users hide in their bio"
ENABLED_BY_DEFAULT = False
COLOURS = re.compile(r"\[(#[0-9a-fA-F]{6}),(#[0-9a-fA-F]{6})\]")


def decode(bio):
    hidden = "".join(chr(ord(c) - 0xE0000) for c in bio if 0xE0000 <= ord(c) <= 0xE007F)
    m = COLOURS.search(hidden)
    return [int(m.group(1)[1:], 16), int(m.group(2)[1:], 16)] if m else None


def encode(text):
    return "".join(chr(0xE0000 + ord(c)) for c in text)


def theme(d):
    bio = d.get("bio")
    if not isinstance(bio, str) or not d.keys() & {"theme_colors", "accent_color", "banner"}:
        return False
    colours = decode(bio)
    if not colours or d.get("theme_colors") == colours:
        return False
    d["theme_colors"] = colours
    return True


def on_response(req, data):
    if "/profile" in req.oncord_path:
        return walk(data, theme)


def on_dispatch(event, data):
    if event in ("USER_PROFILE_UPDATE", "GUILD_MEMBER_PROFILE_UPDATE"):
        return walk(data, theme)


def on_command(args):
    words = args.split()
    if len(words) == 3 and words[0].lower() == "make" and COLOURS.fullmatch("[{},{}]".format(*words[1:])):
        return ("Copy everything between the arrows (it's invisible) and paste it at the end of your bio:\n"
                "→{}←".format(encode("[{},{}]".format(words[1].lower(), words[2].lower()))))
    if words and words[0].lower() == "make":
        return "Use `fakeprofilethemes make #primary #accent`, e.g. `#ff0000 #00ff00`."
    return None
