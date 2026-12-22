# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import FakeApi  # noqa: E402

from parity_common import ME, P, dispatch, set_setting, turn_on  # noqa: E402

import oncord  # noqa: E402

calls = []


from datetime import UTC, datetime, timedelta  # noqa: E402


def test_parity_show_hidden_things():
    N = "ShowHiddenThings"
    pl = P[N]
    assert pl.DESCRIPTION
    turn_on(N)
    soon = (datetime.now(UTC) + timedelta(hours=1)).isoformat()
    past = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
    dispatch(
        "GUILD_CREATE",
        {
            "id": "1",
            "properties": {"name": "Uno", "features": []},
            "incidents_data": {"invites_disabled_until": soon, "dms_disabled_until": None},
            "members": [{"user": {"id": "5", "username": "quiet"}, "communication_disabled_until": soon}],
        },
    )
    dispatch(
        "MESSAGE_CREATE",
        {
            "id": "9",
            "guild_id": "1",
            "author": {"id": "6", "username": "loud"},
            "member": {"nick": "Loud", "communication_disabled_until": soon},
        },
    )
    dispatch(
        "GUILD_MEMBER_UPDATE",
        {"guild_id": "1", "user": {"id": "7", "username": "old"}, "communication_disabled_until": past},
    )
    dispatch("GUILD_UPDATE", {"id": "2", "name": "Dos", "features": ["INVITES_DISABLED"]})
    out = oncord.plugin_command(N, "timeouts")
    assert "quiet (5) in Uno" in out and "Loud (6)" in out and "(7)" not in out, out
    dispatch(
        "GUILD_MEMBER_UPDATE",
        {"guild_id": "1", "user": {"id": "5", "username": "quiet"}, "communication_disabled_until": None},
    )
    assert "(5)" not in oncord.plugin_command(N, "timeouts")
    out = oncord.plugin_command(N, "servers")
    assert "Uno: invites paused until" in out and "Dos: invites paused" in out, out
    pl.api = FakeApi(
        {
            ("GET", "/guilds/1/members/6"): (
                200,
                {
                    "user": {"id": "6", "username": "loud"},
                    "nick": "Loud",
                    "joined_at": "2024-01-01T00:00:00+00:00",
                    "roles": ["8"],
                    "communication_disabled_until": soon,
                    "flags": 1,
                },
            )
        },
        calls,
    )
    out = oncord.plugin_command(N, "member Uno 6")
    assert "Timed out until" in out and "Rejoined" in out and "<@&8>" in out, out
    set_setting(N, "showModView", False)
    assert "Use" in oncord.plugin_command(N, "member Uno 6")
    assert "Timeouts" in oncord.plugin_command(N, "")
    print("ShowHiddenThings ok")


def test_servers_ready_leaves_out():
    """READY says nothing of a server that didn't change: its paused invites are asked for, once."""
    N, asked = "ShowHiddenThings", []
    pl = P[N]
    turn_on(N)
    pl.servers.clear()
    dispatch(
        "READY",
        {
            "user": {"id": ME},
            "guilds": [
                {"id": "31", "data_mode": "partial", "partial_updates": {}},
                {"id": "32", "data_mode": "partial", "partial_updates": {}},
            ],
        },
    )
    pl.api = FakeApi(
        {
            ("GET", "/users/@me/guilds"): (
                200,
                [
                    {"id": "31", "name": "Tres", "features": ["INVITES_DISABLED"]},
                    {"id": "32", "name": "Cuatro", "features": []},
                ],
            ),
            ("GET", "/guilds/31"): (200, {"id": "31", "name": "Tres", "features": ["INVITES_DISABLED"]}),
        },
        asked,
    )
    pl.menu_server("31")
    pl.menu_server("31")
    assert pl.servers["31"]["feature"] is True and len(asked) == 1, asked
    for _ in range(2):
        out = oncord.plugin_command(N, "servers")
        assert "Tres: invites paused" in out and "Cuatro" not in out, out
    assert len(asked) == 2, asked


if __name__ == "__main__":
    test_parity_show_hidden_things()
    test_servers_ready_leaves_out()
