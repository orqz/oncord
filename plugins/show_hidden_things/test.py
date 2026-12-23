# SPDX-License-Identifier: GPL-3.0-or-later
"""ShowHiddenThings: timeouts, paused invites, mod view. No network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from datetime import UTC, datetime, timedelta  # noqa: E402

from helpers import FakeApi, temp_xdg, wait_for  # noqa: E402

temp_xdg()  # before the plugins load, so their native-*.txt go here
from parity_common import ME, P, answer, dispatch, menu, set_setting, turn_on  # noqa: E402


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
    out = menu("server", N, "hidden", "1")
    assert "**Uno**" in out and "Invites paused until" in out and "DMs paused" not in out, out
    assert "quiet (5) timed out until" in out and "Loud (6)" in out and "(7)" not in out, out
    dispatch(
        "GUILD_MEMBER_UPDATE",
        {"guild_id": "1", "user": {"id": "5", "username": "quiet"}, "communication_disabled_until": None},
    )
    assert "(5)" not in menu("server", N, "hidden", "1")
    out = menu("server", N, "hidden", "2")
    assert "**Dos**" in out and "Invites paused" in out, out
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
        }
    )
    out = menu("user", N, "modview", "6", "1")
    assert "Timed out until" in out and "Rejoined" in out and "<@&8>" in out, out
    set_setting(N, "showModView", False)
    assert "turn on Member details" in menu("user", N, "modview", "6", "1")
    set_setting(N, "showInvitesPaused", False)
    out = menu("server", N, "hidden", "1")
    assert "Loud (6)" in out and "Invites" not in out, out
    set_setting(N, "showTimeouts", False)
    assert menu("server", N, "hidden", "1") == "Nothing hidden seen in Uno."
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
            ("GET", "/guilds/31"): (200, {"id": "31", "name": "Tres", "features": ["INVITES_DISABLED"]}),
            ("GET", "/guilds/32"): (200, {"id": "32", "name": "Cuatro", "features": []}),
        },
        asked,
    )
    for _ in range(2):
        out = menu("server", N, "hidden", "31")
        assert "**Tres**" in out and "Invites paused" in out, out
        assert menu("server", N, "hidden", "32") == "Nothing hidden seen in Cuatro."
    assert len(asked) == 2, asked


def test_marks_in_the_member_list():
    """native.c's file: who is timed out where, without those whose timeout ended"""
    N = "ShowHiddenThings"
    pl = P[N]
    turn_on(N)
    set_setting(N, "showTimeouts", True)

    def timeout(gid, uid, seconds):
        until = (datetime.now(UTC) + timedelta(seconds=seconds)).isoformat() if seconds else None
        member = {"guild_id": gid, "user": {"id": uid, "username": "x"}, "communication_disabled_until": until}
        dispatch("GUILD_MEMBER_UPDATE", member)

    def says():
        return pl.FILE.path.read_text(encoding="utf-8")

    pl.timeouts.clear()
    timeout("1", "5", 600)
    timeout("2", "5", 600)
    timeout("1", "6", 0.2)
    assert says() == "5\t1 2\n6\t1\n", says()
    assert wait_for(lambda: says() == "5\t1 2\n"), says()  # no event says that one ended
    timeout("2", "5", 0)
    assert says() == "5\t1\n", says()
    set_setting(N, "showTimeouts", False)
    assert says() == "", says()
    print("ShowHiddenThings marks ok")


def test_marks_in_chat():
    """native.chat.c's file: the messages of people who are timed out there, and until when"""
    N = "ShowHiddenThings"
    pl = P[N]
    turn_on(N)
    set_setting(N, "showTimeouts", True)
    end = datetime.now(UTC) + timedelta(hours=1)
    until = str(int(end.timestamp()))

    def says():
        return pl.CHAT.path.read_text(encoding="utf-8").split()

    def message(mid, uid, gid="1", timeout=None):
        member = {"communication_disabled_until": timeout}
        return {"id": mid, "channel_id": gid + "0", "guild_id": gid, "author": {"id": uid}, "member": member}

    dispatch("GUILD_CREATE", {"id": "1", "channels": [{"id": "10"}]})
    for cid in ("10", "20"):  # on screen
        answer(f"/api/v9/channels/{cid}/messages?limit=50", [])
    dispatch("MESSAGE_CREATE", message("100", "7", timeout=end.isoformat()))
    dispatch("MESSAGE_CREATE", message("101", "8"))
    dispatch("MESSAGE_CREATE", message("102", "7", gid="2"))
    assert says() == ["100", until], says()
    member = {"guild_id": "1", "user": {"id": "8", "username": "x"}, "communication_disabled_until": end.isoformat()}
    dispatch("GUILD_MEMBER_UPDATE", member)
    assert says() == ["100", until, "101", until], says()
    dispatch("GUILD_MEMBER_UPDATE", {**member, "communication_disabled_until": None})
    assert says() == ["100", until], says()
    past = [{k: v for k, v in message(m, "7").items() if k not in ("guild_id", "member")} for m in ("90", "91")]
    answer("/api/v9/channels/10/messages?limit=50", past)
    assert sorted(says()) == sorted(["100", until, "90", until, "91", until]), says()
    set_setting(N, "showTimeouts", False)
    assert says() == [], says()
    print("ShowHiddenThings in chat ok")


if __name__ == "__main__":
    test_marks_in_chat()
    test_marks_in_the_member_list()
    test_parity_show_hidden_things()
    test_servers_ready_leaves_out()
