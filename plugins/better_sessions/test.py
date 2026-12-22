# SPDX-License-Identifier: GPL-3.0-or-later
"""BetterSessions, with no network (api faked)."""

import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, dispatch, notes, turn_on

import oncord


def test_parity_better_sessions():
    bs = P["BetterSessions"]
    turn_on("BetterSessions")
    assert bs.DESCRIPTION and bs.ENABLED_BY_DEFAULT is False

    sessions = [
        {
            "id_hash": "AbCdEfGh1234",
            "approx_last_used_time": "2026-12-20T10:00:00+00:00",
            "client_info": {"os": "Windows", "platform": "Discord Client", "location": "Athens, Greece"},
        },
        {
            "id_hash": "XyZ987654321",
            "approx_last_used_time": "2026-12-21T09:00:00.123000+00:00",
            "client_info": {"os": "iOS", "platform": "Discord iOS", "location": "London, UK"},
        },
    ]
    asked = []

    def fake(method, path, body=None, timeout=10):
        asked.append((method, path, body))
        if method == "GET" and path == "/auth/sessions":
            return 200, {"user_sessions": [dict(s) for s in sessions]}
        if method == "POST" and path == "/auth/sessions/logout":
            if body["session_id_hashes"] == ["MFA000000000"]:
                return 401, {"message": "Two factor is required for this operation", "code": 60003}
            sessions[:] = [s for s in sessions if s["id_hash"] not in body["session_id_hashes"]]
            return 204, None
        return 404, None

    bs.api = fake

    def cmd(a):
        return oncord.plugin_command("BetterSessions", a)

    dispatch("READY", {"user": {"id": ME}, "auth_session_id_hash": "XyZ987654321"})
    for _ in range(100):
        if bs.store()[2] is not None:
            break
        time.sleep(0.02)
    assert sorted(bs.store()[2]) == ["AbCdEfGh1234", "XyZ987654321"] and not notes

    out = cmd("list")
    assert "`AbCdEfGh`" in out and "Windows · Discord Client" in out and "Athens, Greece" in out, out
    assert (
        "<t:1797760800:R>" in out and out.index("XyZ98765") < out.index("AbCdEfGh") and "this one" in out.split("\n")[1]
    ), out

    assert "**Gaming PC***" in cmd("rename AbC Gaming PC")
    assert "Gaming PC*" in cmd("list") and bs.store()[1] == {"AbCdEfGh1234": "Gaming PC"}
    assert "Windows · Discord Client" in cmd("rename abcd")
    assert bs.store()[1] == {}

    assert "using now" in cmd("logout XyZ") and not [a for a in asked if a[0] == "POST"]
    assert "No session" in cmd("logout nope")
    sessions.append({"id_hash": "AbXX00000000", "approx_last_used_time": None, "client_info": {}})
    assert "matches 2" in cmd("logout Ab")
    out = cmd("logout AbC")
    assert (
        asked[-1] == ("POST", "/auth/sessions/logout", {"session_id_hashes": ["AbCdEfGh1234"]}) and "Logged out" in out
    ), out
    assert all(s["id_hash"] != "AbCdEfGh1234" for s in sessions)
    sessions.append({"id_hash": "MFA000000000", "client_info": {"os": "Linux"}})
    assert "2FA" in cmd("logout MFA")

    # a new session is told about on the next check
    sessions.append(
        {
            "id_hash": "NEW111111111",
            "approx_last_used_time": "2026-12-21T10:00:00Z",
            "client_info": {"os": "Android", "platform": "Discord Android", "location": "Paris, France"},
        }
    )
    bs.check()
    assert any("A device logged in" in t and "Android" in t and "Paris, France" in t for t in notes), notes
    k = len(notes)
    bs.check()
    assert len(notes) == k  # once

    assert cmd("") == cmd("list") and "Sessions" in cmd("")
    assert "Use:" in cmd("dance") and "Use:" in cmd("logout")
    assert bs.when({"approx_last_used_time": "bad"}) == "some time ago"

    # READY again (a reconnect) within MIN_INTERVAL minutes: no new GET /auth/sessions
    def gets():
        return sum(1 for a in asked if a[:2] == ("GET", "/auth/sessions"))

    n = gets()
    for _ in range(5):
        dispatch("READY", {"user": {"id": ME}, "auth_session_id_hash": "XyZ987654321"})
    time.sleep(0.1)
    assert gets() == n, (gets(), n)
    bs.state["checked"] -= bs.MIN_INTERVAL * 60  # ten minutes later: checked again
    dispatch("READY", {"user": {"id": ME}, "auth_session_id_hash": "XyZ987654321"})
    for _ in range(100):
        if gets() > n:
            break
        time.sleep(0.02)
    assert gets() == n + 1
    print("BetterSessions ok")


if __name__ == "__main__":
    test_parity_better_sessions()
