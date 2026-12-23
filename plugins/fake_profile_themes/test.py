# SPDX-License-Identifier: GPL-3.0-or-later
"""FakeProfileThemes: reading the hidden colours. No network."""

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

    # a leading space, 3y3 characters, padded to 6 digits: what other clients write
    assert ft.decode("bio" + hide("[#ff0000,#0000ff]")) == [0xFF0000, 0xFF]
    # decode takes 1-6 hex digits
    assert ft.decode("bio" + hide("[#f,#00ff00]")) == [0xF, 0x00FF00]
    assert ft.decode("bio" + hide("[#1234567,#0]")) is None
    assert ft.decode("plain bio") is None and ft.decode("[#ff0000,#0000ff]") is None

    turn_on("FakeProfileThemes")
    assert ft.SETTINGS.store.nitroFirst is True
    hidden = hide("[#123456,#654321]")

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

    assert ("FakeProfileThemes", "nitroFirst") in [r[:2] for r in oncord.plugin_setting_rows()]
    # the text for your own bio: what the plugin, and Vencord's, reads again
    copied, said = [], []
    ft.copy_text, ft.notify = lambda text: copied.append(text) or True, said.append
    set_setting("FakeProfileThemes", "primary", "#0a0B0c")
    set_setting("FakeProfileThemes", "accent", "fff")
    assert not copied
    assert ft.bio_button() == [("copy", "Copy Text for My Bio")]
    set_setting("FakeProfileThemes", "bio", "copy")
    assert ft.bio_button() == [("copy", "Copied. Copy Again")]
    assert ft.decode("me" + copied[0]) == [0x0A0B0C, 0xFFFFFF] and len(said) == 1
    assert copied[0][0] == " " and [chr(ord(c) - 0xE0000) for c in copied[0][1:]] == list("[#0a0b0c,#ffffff]")
    assert ft.SETTINGS.store.bio == ""

    turn_on()
    print("FakeProfileThemes parity ok")


if __name__ == "__main__":
    test_parity_fake_profile_themes()
