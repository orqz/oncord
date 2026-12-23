# SPDX-License-Identifier: GPL-3.0-or-later
"""ServerInfo's server menu entry: a short notice. No network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, menu, turn_on


def test_server_info():
    N = "ServerInfo"
    pl = P[N]
    turn_on(N)
    pl.api = (
        lambda method, path, *a, **k: (
            200,
            {
                "id": "175928847299117063",
                "name": "Home",
                "owner_id": "7",
                "approximate_member_count": 12345,
                "approximate_presence_count": 678,
                "premium_tier": 2,
                "premium_subscription_count": 9,
                "features": [],
                "roles": [],
                "emojis": [],
                "stickers": [],
            },
        )
        if path.startswith("/guilds/175928847299117063?")
        else (404, None)
    )
    out = menu("server", N, "info", "175928847299117063")
    for part in ("Home", "12,345", "2016", "9"):
        assert part in out, out
    assert len(out) <= 300 and "**" not in out and "<" not in out, out
    assert "404" in menu("server", N, "info", "6")

    # the dialog: everything, with the owner's name from their profile
    shown, asked = [], []
    pl.dialogs.show = lambda *a, **k: shown.append((a, k)) or True
    pl.find_user = lambda uid, gid: asked.append((uid, gid)) or ({"id": "7", "global_name": "Ann"}, 200, None)
    assert not menu("server", N, "info", "175928847299117063") and asked == [("7", "175928847299117063")]
    (args, look) = shown[0]
    rows = dict(look["fields"])
    assert args[:2] == (N, "Home") and rows["Owner"] == "Ann" and rows["Boosts"] == "9 (level 2)", (args, rows)
    assert "Invite Link" not in rows and look["buttons"] == []
    pl.find_user = lambda uid, gid: (None, 403, None)
    menu("server", N, "info", "175928847299117063")
    assert "Owner" not in dict(shown[-1][1]["fields"])
    print("ServerInfo ok")


if __name__ == "__main__":
    test_server_info()
