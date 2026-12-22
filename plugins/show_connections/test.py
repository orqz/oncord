# SPDX-License-Identifier: GPL-3.0-or-later
"""ShowConnections, with no network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import METHOD_PATH, FakeApi  # noqa: E402

from parity_common import P, menu, turn_on

import oncord


def test_parity_show_connections():
    sc = P["ShowConnections"]
    turn_on("ShowConnections")
    assert sc.DESCRIPTION and sc.ENABLED_BY_DEFAULT is False
    asked = []
    sc.api = FakeApi(
        {
            "/users/77/profile": (
                200,
                {
                    "user": {"id": "77"},
                    "connected_accounts": [
                        {"type": "github", "id": "1", "name": "orqz", "verified": True},
                        {"type": "steam", "id": "7656", "name": "orq", "verified": True},
                        {"type": "spotify", "id": "abc", "name": "Orqz", "verified": False},
                        {"type": "xbox", "id": "x", "name": "Gamer", "verified": True},
                        {"type": "mastodon", "id": "m", "name": "@me@mas.to", "verified": False},
                        {"type": "somethingnew", "id": "n", "name": "who"},
                    ],
                },
            ),
            "/users/78/profile": (200, {"connected_accounts": []}),
        },
        asked,
        record=METHOD_PATH,
        miss=(404, {"message": "Unknown User"}),
        fresh=True,
    )
    out = oncord.plugin_command("ShowConnections", "<@77>")
    assert asked[-1] == ("GET", "/users/77/profile")
    assert "(6)" in out and "- **GitHub**: orqz ✅ <https://github.com/orqz>" in out, out
    assert "<https://steamcommunity.com/profiles/7656>" in out and "<https://open.spotify.com/user/abc>" in out
    assert "- **Spotify**: Orqz <" in out
    assert "- **Xbox**: Gamer ✅" in out and "- **Xbox**: Gamer ✅ <" not in out
    assert "<https://mas.to/@me>" in out and "- **Somethingnew**: who" in out
    assert "no connections" in oncord.plugin_command("ShowConnections", "78")
    assert "Couldn't" in oncord.plugin_command("ShowConnections", "<@!79>")
    assert "Use:" in oncord.plugin_command("ShowConnections", "bob")
    assert oncord.plugin_command("ShowConnections", "  ") is None

    out = menu("user", "ShowConnections", "show", "77")
    assert out.endswith(": GitHub orqz, Steam orq, Spotify Orqz, Xbox Gamer, Mastodon @me@mas.to, Somethingnew who"), (
        out
    )
    assert "shows no connections" in menu("user", "ShowConnections", "show", "78")
    assert "404" in menu("user", "ShowConnections", "show", "79")
    print("ShowConnections ok")


if __name__ == "__main__":
    test_parity_show_connections()
