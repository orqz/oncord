# SPDX-License-Identifier: GPL-3.0-or-later
"""ShowConnections, with no network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import METHOD_PATH, FakeApi  # noqa: E402

from parity_common import P, menu, turn_on


def test_parity_show_connections():
    sc = P["ShowConnections"]
    turn_on("ShowConnections")
    assert sc.DESCRIPTION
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
    out = menu("user", "ShowConnections", "show", "77")
    assert asked == [("GET", "/users/77/profile")]
    assert out.endswith(": GitHub orqz, Steam orq, Spotify Orqz, Xbox Gamer, Mastodon @me@mas.to, Somethingnew who"), (
        out
    )
    assert "shows no connections" in menu("user", "ShowConnections", "show", "78")
    assert "404" in menu("user", "ShowConnections", "show", "79")
    print("ShowConnections ok")


if __name__ == "__main__":
    test_parity_show_connections()
