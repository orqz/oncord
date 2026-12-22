# SPDX-License-Identifier: GPL-3.0-or-later
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import PATH, FakeApi  # noqa: E402

from parity_common import ME, P, dispatch, menu, notes, sent, set_setting, turn_on

import oncord


def test_parity_read_all_notifications():
    NAME = "ReadAllNotifications"
    pl = P[NAME]
    calls = []
    pl.api = FakeApi(calls=calls, miss=(200, {}), fresh=True)
    turn_on(NAME)
    assert pl.DESCRIPTION
    assert pl.SETTINGS.store.includeDMs is False

    dispatch(
        "READY",
        {
            "user": {"id": ME},
            "guilds": [
                {
                    "id": "g",
                    "channels": [
                        {"id": "cat", "type": 4, "last_message_id": "99"},
                        {"id": "c1", "type": 0, "last_message_id": "20"},
                        {"id": "c2", "type": 0, "last_message_id": "5"},
                        {"id": "v1", "type": 2, "last_message_id": "8"},
                    ],
                    "threads": [{"id": "t1", "type": 11, "last_message_id": "40", "member": {}}],
                }
            ],
            "private_channels": [{"id": "d1", "type": 1, "last_message_id": "30"}],
            "read_state": {
                "entries": [
                    {"id": "c1", "last_message_id": "10"},
                    {"id": "c2", "last_message_id": "5"},
                    {"id": "v1", "last_message_id": "1"},
                    {"id": "t1", "last_message_id": "1"},
                ]
            },
        },
    )
    # a thread you're not in, and a joined one later archived
    dispatch("THREAD_CREATE", {"id": "t2", "type": 11, "guild_id": "g", "last_message_id": "50", "owner_id": "77"})
    dispatch("THREAD_CREATE", {"id": "t3", "type": 11, "guild_id": "g", "last_message_id": "60", "owner_id": ME})
    dispatch("MESSAGE_CREATE", {"id": "61", "channel_id": "t3", "guild_id": "g", "author": {"id": "77"}})
    assert sorted(c for c, _ in pl.unread()) == ["c1", "t1", "t3", "v1"], pl.unread()
    dispatch("THREAD_UPDATE", {"id": "t3", "type": 11, "guild_id": "g", "thread_metadata": {"archived": True}})
    assert sorted(c for c, _ in pl.unread()) == ["c1", "t1", "v1"]
    dispatch("MESSAGE_ACK", {"channel_id": "v1", "message_id": "8"})
    assert "2 channels" in oncord.plugin_command(NAME, "now")
    assert calls[0][1] == "/read-states/ack-bulk" and len(calls[0][2]["read_states"]) == 2
    assert {r["channel_id"]: r["message_id"] for r in calls[0][2]["read_states"]} == {"c1": "20", "t1": "40"}
    assert sum(1 for e, _ in sent if e == "MESSAGE_ACK") == 2
    assert oncord.plugin_command(NAME, "now") == "Nothing unread."
    # DMs only with the oncord extra
    set_setting(NAME, "includeDMs", True)
    assert "1 channel" in oncord.plugin_command(NAME, "now")
    assert calls[-1][2]["read_states"][0]["channel_id"] == "d1"
    dispatch("GUILD_DELETE", {"id": "g"})
    dispatch("MESSAGE_CREATE", {"id": "70", "channel_id": "c1", "guild_id": "g", "author": {"id": "77"}})
    assert pl.unread() == []

    import time

    import oncord_api

    asked = []
    oncord_api.api = FakeApi(
        {
            "/guilds/p/channels": (
                200,
                [
                    {"id": "p1", "type": 0, "guild_id": "p", "last_message_id": "9"},
                    {"id": "p2", "type": 0, "guild_id": "p", "last_message_id": "7"},
                    {"id": "pc", "type": 4, "guild_id": "p"},
                ],
            )
        },
        asked,
        record=PATH,
        fresh=True,
    )
    set_setting(NAME, "includeDMs", False)
    dispatch(
        "READY",
        {
            "user": {"id": ME},
            "guilds": [
                {
                    "id": "p",
                    "data_mode": "partial",
                    "partial_updates": {},
                    "threads": [],
                    "channel_updates": [{"id": "p1", "last_message_id": "9", "last_pin_timestamp": None}],
                }
            ],
            "private_channels": [],
            "read_state": {"entries": [{"id": "p1", "last_message_id": "3"}, {"id": "p2", "last_message_id": "2"}]},
        },
    )
    assert pl.unread() == [("p1", "9")], pl.unread()
    assert pl.unseen_servers() == ["p"]
    calls.clear()
    notes.clear()
    r = oncord.plugin_command(NAME, "now")
    assert r.startswith("Done: 1 channel now read.") and "1 server oncord hasn't seen whole" in r, r
    end = time.time() + 3
    while not notes and time.time() < end:
        time.sleep(0.02)
    assert notes == ["Done: 1 more channel now read."], notes
    assert asked == ["/guilds/p/channels"], asked
    assert [r["channel_id"] for c in calls for r in c[2]["read_states"]] == ["p1", "p2"], calls
    assert pl.unread() == [] and pl.unseen_servers() == []
    turn_on()
    dispatch("MESSAGE_CREATE", {"id": "20", "channel_id": "p2", "guild_id": "p", "author": {"id": "77"}})
    turn_on(NAME)
    assert pl.unread() == [("p2", "20")], pl.unread()

    calls.clear()
    assert menu("server", NAME, "all", "5") == "Done: 1 channel now read." and pl.unread() == []
    assert [r["channel_id"] for c in calls for r in c[2]["read_states"]] == ["p2"]
    print("ReadAllNotifications parity ok")


if __name__ == "__main__":
    test_parity_read_all_notifications()
