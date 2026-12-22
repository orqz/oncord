# SPDX-License-Identifier: GPL-3.0-or-later
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, answer, dispatch, notes, send, sent, set_setting, turn_on  # noqa: F401

import oncord_api


def test_parity_no_blocked_messages():
    NB = "NoBlockedMessages"
    nb = P[NB]
    turn_on(NB)

    assert nb.DESCRIPTION
    assert nb.SETTINGS.store.ignoreMessages is False
    assert nb.SETTINGS.store.applyToIgnoredUsers is True

    def msg(uid, mid="1"):
        return {"id": mid, "channel_id": "9", "author": {"id": uid}, "content": "x"}

    # READY: blocked (type 2), ignored (user_ignored), friend
    dispatch(
        "READY",
        {
            "relationships": [
                {"id": "66", "type": 2},
                {"id": "77", "type": 0, "user_ignored": True},
                {"id": "88", "type": 1, "user_ignored": False},
            ]
        },
    )
    assert dispatch("MESSAGE_CREATE", msg("66")) is oncord_api.DROP, "blocked dropped live"
    assert dispatch("MESSAGE_CREATE", msg("77")) is oncord_api.DROP, "ignored dropped (applyToIgnoredUsers default on)"
    assert dispatch("MESSAGE_CREATE", msg("88")) is not oncord_api.DROP

    # fetched lists lose them
    out = answer("/api/v9/channels/9/messages?limit=50", [msg("66", "1"), msg("77", "2"), msg("88", "3")])
    assert [m["id"] for m in out] == ["3"], out

    # applyToIgnoredUsers off: ignored users are shown again, blocked still hidden
    set_setting(NB, "applyToIgnoredUsers", False)
    assert dispatch("MESSAGE_CREATE", msg("77")) is not oncord_api.DROP
    assert dispatch("MESSAGE_CREATE", msg("66")) is oncord_api.DROP
    out = answer("/api/v9/channels/9/messages", [msg("66", "1"), msg("77", "2")])
    assert [m["id"] for m in out] == ["2"], out
    set_setting(NB, "applyToIgnoredUsers", True)

    set_setting(NB, "ignoreMessages", True)
    assert dispatch("MESSAGE_CREATE", msg("66")) is oncord_api.DROP
    assert dispatch("MESSAGE_CREATE", msg("88")) is not oncord_api.DROP
    set_setting(NB, "ignoreMessages", False)

    # relationship changes
    dispatch("RELATIONSHIP_UPDATE", {"id": "88", "type": 1, "user_ignored": True})
    assert dispatch("MESSAGE_CREATE", msg("88")) is oncord_api.DROP, "newly ignored friend"
    dispatch("RELATIONSHIP_UPDATE", {"id": "88", "user_ignored": False})
    assert dispatch("MESSAGE_CREATE", msg("88")) is not oncord_api.DROP, "un-ignored"
    dispatch("RELATIONSHIP_UPDATE", {"id": "88", "type": 2})
    assert dispatch("MESSAGE_CREATE", msg("88")) is oncord_api.DROP, "friend -> blocked via update"
    dispatch("RELATIONSHIP_ADD", {"id": "99", "type": 2, "user": {"id": "99"}})
    assert dispatch("MESSAGE_CREATE", msg("99")) is oncord_api.DROP
    dispatch("RELATIONSHIP_REMOVE", {"id": "66", "type": 2})
    assert dispatch("MESSAGE_CREATE", msg("66")) is not oncord_api.DROP, "unblocked"
    dispatch("RELATIONSHIP_REMOVE", {"id": "77"})
    assert dispatch("MESSAGE_CREATE", msg("77")) is not oncord_api.DROP, "un-ignored via remove"

    # replies quoting a blocked user's message are left alone
    r = msg("5", "10")
    r["referenced_message"] = msg("99", "11")
    assert dispatch("MESSAGE_CREATE", r) is not oncord_api.DROP and r["referenced_message"]["author"]["id"] == "99"
    out = answer("/api/v9/channels/9/messages", [r])
    assert out[0]["referenced_message"]["id"] == "11"

    # off: nothing happens
    turn_on()
    assert dispatch("MESSAGE_CREATE", msg("99")) is not oncord_api.DROP
    out = answer("/api/v9/channels/9/messages", [msg("99")])
    assert len(out) == 1

    print("NoBlockedMessages parity ok")


if __name__ == "__main__":
    test_parity_no_blocked_messages()
