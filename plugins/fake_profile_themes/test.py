# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, answer, dispatch, set_setting, turn_on

import oncord


def test_parity_fake_profile_themes():
    ft = P["FakeProfileThemes"]
    assert ft.DESCRIPTION
    d = ft.SETTINGS.defs["nitroFirst"]
    assert (
        d["type"] == "select"
        and d["default"] is True
        and d["description"] == "Whose colours show when a profile has both"
    )
    assert d["options"] == [(True, "The Nitro ones"), (False, "The ones in the bio")]

    def hide(text):
        return " " + "".join(chr(0xE0000 + ord(c)) for c in text)

    assert ft.hide_colours(0xFF0000, 0xFF) == hide("[#ff0000,#0000ff]")
    assert ft.decode("bio" + ft.hide_colours(0xFF0000, 0xFF)) == [0xFF0000, 0xFF]
    # decode takes 1-6 hex digits
    assert ft.decode("bio" + ft.encode("[#f,#00ff00]")) == [0xF, 0x00FF00]
    assert ft.decode("bio" + ft.encode("[#1234567,#0]")) is None
    assert ft.decode("plain bio") is None and ft.decode("[#ff0000,#0000ff]") is None

    turn_on("FakeProfileThemes")
    assert ft.SETTINGS.store.nitroFirst is True
    hidden = ft.hide_colours(0x123456, 0x654321)

    def prof(theme):
        return answer(
            "/api/v9/users/9/profile",
            {
                "user": {"id": "9", "username": "x"},
                "user_profile": {"bio": "hi" + hidden, "theme_colors": theme, "accent_color": None},
            },
        )["user_profile"]["theme_colors"]

    assert prof(None) == [0x123456, 0x654321], "no Nitro colours: fake ones"
    assert prof([1, 2]) == [1, 2], "nitroFirst: Nitro colours win"
    set_setting("FakeProfileThemes", "nitroFirst", "The ones in the bio")
    assert ft.SETTINGS.store.nitroFirst is False
    assert prof([1, 2]) == [0x123456, 0x654321], "Fake colours win"
    set_setting("FakeProfileThemes", "nitroFirst", "true")
    assert ft.SETTINGS.store.nitroFirst is True

    # profile update events too
    ev = dispatch("USER_PROFILE_UPDATE", {"user": {"id": "9"}, "user_profile": {"bio": hidden, "theme_colors": None}})
    assert ev["user_profile"]["theme_colors"] == [0x123456, 0x654321]
    # never your own profile: its editor could save them
    own = {"user": {"id": ME}, "user_profile": {"bio": hidden, "theme_colors": None}}
    assert dispatch("USER_PROFILE_UPDATE", own)["user_profile"]["theme_colors"] is None
    assert answer(f"/api/v9/users/{ME}/profile", own)["user_profile"]["theme_colors"] is None
    assert answer("/api/v9/users/@me/profile", own, "PATCH")["user_profile"]["theme_colors"] is None

    out = oncord.plugin_command("FakeProfileThemes", "make #FF0000 #f")
    assert "→" + ft.hide_colours(0xFF0000, 0xF) + "←" in out, out
    assert "Use `fakeprofilethemes make" in oncord.plugin_command("FakeProfileThemes", "make #ff0000")
    assert "Use `fakeprofilethemes make" in oncord.plugin_command("FakeProfileThemes", "make #1234567 #0")
    assert ("FakeProfileThemes", "nitroFirst") in [r[:2] for r in oncord.plugin_setting_rows()]
    turn_on()
    print("FakeProfileThemes parity ok")


if __name__ == "__main__":
    test_parity_fake_profile_themes()
