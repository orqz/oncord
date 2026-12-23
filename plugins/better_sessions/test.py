# SPDX-License-Identifier: GPL-3.0-or-later
"""BetterSessions, with no network (api faked)."""

import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, answer, dispatch, notes, turn_on

import oncord_api
import plugin_commands


def test_parity_better_sessions():
    bs = P["BetterSessions"]
    turn_on("BetterSessions")
    assert bs.DESCRIPTION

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
        return 404, None

    bs.api = fake

    def known():
        return oncord_api.config("BetterSessions").get("known")

    # the first check, at READY, only learns what's there
    dispatch("READY", {"user": {"id": ME}, "auth_session_id_hash": "XyZ987654321"})
    for _ in range(100):
        if known() is not None:
            break
        time.sleep(0.02)
    assert known() == ["AbCdEfGh1234", "XyZ987654321"] and not notes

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
    sessions.pop()
    bs.check()
    assert known() == ["AbCdEfGh1234", "XyZ987654321"], "a session that is gone is forgotten"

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

    # names: on the settings page, and in the answer for Phoenix's Devices page
    def rows():
        found = [r for r in plugin_commands.plugin_setting_rows() if r[0] == "BetterSessions" and r[1][:5] == "name:"]
        return {r[4]: r for r in found}

    def page():
        got = answer("/api/v9/auth/sessions", {"user_sessions": [dict(s) for s in sessions]})
        return [tuple(s["client_info"].values()) for s in got["user_sessions"]]

    plain = [("Windows", "Discord Client", "Athens, Greece"), ("iOS", "Discord iOS", "London, UK")]
    assert page() == plain
    assert list(rows()) == ["Windows · Discord Client", "iOS · Discord iOS"]
    assert rows()["iOS · Discord iOS"][5] == "London, UK" and not rows()["iOS · Discord iOS"][6]
    n = gets()
    plugin_commands.set_plugin_setting("BetterSessions", "name:XyZ987654321", " My  phone ")
    assert page() == [plain[0], ("iOS", "My phone", "Discord iOS · London, UK")]
    assert rows()["iOS · Discord iOS"][3] == "My phone" and rows()["iOS · Discord iOS"][6] == [("", "Delete")]
    plugin_commands.set_plugin_setting("BetterSessions", "name:XyZ987654321", "")
    assert page() == plain and gets() == n
    # one that logged out is forgotten with its name
    plugin_commands.set_plugin_setting("BetterSessions", "name:XyZ987654321", "Phone")
    gone = sessions.pop()
    page()
    sessions.append(gone)
    assert page() == plain and oncord_api.config("BetterSessions")["names"] == {}
    print("BetterSessions ok")


if __name__ == "__main__":
    test_parity_better_sessions()
