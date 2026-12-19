import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parity_common import P, ME, sent, notes, turn_on, set_setting, send, answer, dispatch
import oncord

ft = P["FakeProfileThemes"]
assert ft.DESCRIPTION == "Allows profile theming by hiding the colors in your bio thanks to invisible 3y3 encoding"
d = ft.SETTINGS.defs["nitroFirst"]
assert d["type"] == "select" and d["default"] is True and d["description"] == "Default color source if both are present"
assert d["options"] == [(True, "Nitro colors"), (False, "Fake colors")]

enc = ft.encode([0xff0000, 0xff])
assert enc[0] == " " and "".join(chr(ord(c) - 0xE0000) for c in enc[1:]) == "[#ff0000,#0000ff]"
assert ft.encode("[#a,#b]\n") == " " + "".join(chr(0xE0000 + ord(c)) for c in "[#a,#b]"), "only 0x20-0x7f"
# decode takes 1-6 hex digits
assert ft.decode("bio" + ft.encode("[#f,#00ff00]")) == [0xf, 0x00ff00]
assert ft.decode("bio" + ft.encode("[#1234567,#0]")) is None
assert ft.decode("plain bio") is None

turn_on("FakeProfileThemes")
assert ft.SETTINGS.store.nitroFirst is True
hidden = ft.encode([0x123456, 0x654321])


def prof(theme):
    return answer("/api/v9/users/9/profile", {"user": {"id": "9", "username": "x"},
                                              "user_profile": {"bio": "hi" + hidden, "theme_colors": theme,
                                                               "accent_color": None}})["user_profile"]["theme_colors"]


assert prof(None) == [0x123456, 0x654321], "no Nitro colours: fake ones"
assert prof([1, 2]) == [1, 2], "nitroFirst: Nitro colours win"
set_setting("FakeProfileThemes", "nitroFirst", "Fake colors")
assert ft.SETTINGS.store.nitroFirst is False
assert prof([1, 2]) == [0x123456, 0x654321], "Fake colours win"
set_setting("FakeProfileThemes", "nitroFirst", "true")
assert ft.SETTINGS.store.nitroFirst is True

# profile update events too
ev = dispatch("USER_PROFILE_UPDATE", {"user_profile": {"bio": hidden, "theme_colors": None}})
assert ev["user_profile"]["theme_colors"] == [0x123456, 0x654321]

out = oncord.plugin_command("FakeProfileThemes", "make #FF0000 #f")
assert "→" + ft.encode([0xff0000, 0xf]) + "←" in out, out
assert "Use `fakeprofilethemes make" in oncord.plugin_command("FakeProfileThemes", "make #ff0000")
assert "Use `fakeprofilethemes make" in oncord.plugin_command("FakeProfileThemes", "make #1234567 #0")
assert "nitroFirst" in oncord.plugin_command("FakeProfileThemes", "settings")
turn_on()
print("FakeProfileThemes parity ok")
