# SPDX-License-Identifier: GPL-3.0-or-later
"""NoProfileThemes: other people's cards are plain, also with a banner picture. No network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, answer, turn_on  # noqa: E402

N = "NoProfileThemes"


def profile(uid="9", banner=None, server_banner=None):
    return {
        "user": {"id": uid, "username": "bob", "banner": banner},
        "user_profile": {"theme_colors": [1, 2], "profile_effect": {"id": "3"}, "banner": banner, "bio": "hi"},
        "guild_member_profile": {"theme_colors": None, "banner": server_banner, "pronouns": "they"},
    }


def opened(p):
    return answer(f"/api/v9/users/{p['user']['id']}/profile", p)


def test_no_profile_themes():
    grey = [P[N].GREY] * 2
    turn_on(N)
    p = opened(profile())  # no banner: no theme is the plain card
    assert p["user_profile"] == {"theme_colors": None, "profile_effect": None, "banner": None, "bio": "hi"}
    assert p["guild_member_profile"]["theme_colors"] is None
    for p in (opened(profile(banner="a1")), opened(profile(server_banner="b2"))):
        assert p["user_profile"]["theme_colors"] == p["guild_member_profile"]["theme_colors"] == grey
        assert p["user_profile"]["profile_effect"] is None
    assert opened(profile(banner="a1"))["user"]["banner"] == "a1", "the picture stays"
    assert opened(profile(ME, banner="a1")) == profile(ME, banner="a1"), "yours is left alone"
    p = profile()
    other = {"sku_id": "8", "type": 2}
    p["user_profile"]["collectibles"] = [{"sku_id": "7", "type": 3}, other]
    assert opened(p)["user_profile"]["collectibles"] == [other], "only the effect goes"
    turn_on()
    assert opened(profile(banner="a1")) == profile(banner="a1")


if __name__ == "__main__":
    test_no_profile_themes()
    print("NoProfileThemes ok")
