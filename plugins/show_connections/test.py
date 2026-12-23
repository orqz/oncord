# SPDX-License-Identifier: GPL-3.0-or-later
"""ShowConnections, with no network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import METHOD_PATH, FakeApi  # noqa: E402

from parity_common import P, answer, menu, turn_on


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


def test_profile():
    """The section in a profile: from Phoenix's own answer, with no request."""
    sc, N = P["ShowConnections"], "ShowConnections"
    sc.sections.clear()
    accounts = [
        {"type": "github", "id": "1", "name": "or qz"},
        {"type": "xbox", "id": "x", "name": "Gamer"},
        {"type": "somethingnew", "id": "n", "name": "who\tme"},
    ]
    turn_on()
    answer("/api/v9/users/77/profile", {"user": {"id": "77"}, "connected_accounts": accounts})
    assert not sc.sections.path.exists() or not sc.sections.path.read_text(encoding="utf-8")
    turn_on(N)
    sc.api = lambda *a, **k: 1 / 0
    answer("/api/v9/users/77/profile", {"user": {"id": "77"}, "connected_accounts": accounts})
    uid, gid, look, first, heading, *items = sc.sections.path.read_text(encoding="utf-8").strip("\n").split("\t")
    assert (uid, gid, look, first, heading, len(items)) == ("77", "0", "b", "9", "Connections", 3), items
    name, picture, command, _second, _colour = items[0].split("\x1f")
    assert (name, command) == ("or qz", "open https://github.com/or%20qz") and picture.endswith(".svg")
    assert items[1].split("\x1f")[2] == "copy Gamer" and items[2].split("\x1f")[:2] == ["Somethingnew: who me", ""]
    done = []
    sc.open_link, sc.copy_text, sc.notify = done.append, lambda t: done.append(t) or True, done.append
    sc.on_command(command)
    sc.on_command("copy Gamer")
    assert done == ["https://github.com/or%20qz", "Gamer", "Copied: Gamer"]
    answer("/api/v9/users/77/profile", {"user": {"id": "77"}, "connected_accounts": []})
    assert not sc.sections.path.read_text(encoding="utf-8"), "none left: the section goes"


if __name__ == "__main__":
    test_profile()
    test_parity_show_connections()
