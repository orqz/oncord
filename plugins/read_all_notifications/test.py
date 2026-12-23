# SPDX-License-Identifier: GPL-3.0-or-later
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import PATH, FakeApi, temp_xdg, wait_for  # noqa: E402

temp_xdg()  # before the plugins load, so their native-*.txt go here
from parity_common import ME, P, dispatch, menu, send, sent, set_setting, turn_on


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
    dispatch("MESSAGE_ACK", {"channel_id": "t3", "message_id": "60"})
    dispatch("MESSAGE_CREATE", {"id": "61", "channel_id": "t3", "guild_id": "g", "author": {"id": "77"}})
    assert sorted(c for c, _ in pl.unread()) == ["c1", "t1", "t3", "v1"], pl.unread()
    dispatch("THREAD_UPDATE", {"id": "t3", "type": 11, "guild_id": "g", "thread_metadata": {"archived": True}})
    assert sorted(c for c, _ in pl.unread()) == ["c1", "t1", "v1"]
    dispatch("MESSAGE_ACK", {"channel_id": "v1", "message_id": "8"})

    def click():
        """The entry and its yes; returns what each said."""
        asked = menu("server", NAME, "all", "5")
        return asked, menu("server", NAME, "all-yes", "5")

    asked = menu("server", NAME, "all", "5")
    assert asked.startswith("Mark 2 channels as read") and "Yes, Mark 2 Channels as Read" in asked, asked
    assert not calls, "nothing is sent before the yes"
    assert "2 channels" in menu("server", NAME, "all-yes", "5")
    assert calls[0][1] == "/read-states/ack-bulk" and len(calls[0][2]["read_states"]) == 2
    assert {r["channel_id"]: r["message_id"] for r in calls[0][2]["read_states"]} == {"c1": "20", "t1": "40"}
    assert sum(1 for e, _ in sent if e == "MESSAGE_ACK") == 2
    assert menu("server", NAME, "all", "5") == "Nothing unread."
    # DMs only with the oncord extra
    set_setting(NAME, "includeDMs", True)
    assert menu("server", NAME, "all", "5") == "Nothing unread.", "no read mark: Discord never said it's unread"
    dispatch("MESSAGE_ACK", {"channel_id": "d1", "message_id": "29"})
    asked, said = click()
    assert "and DMs" in asked and "1 channel" in said
    assert calls[-1][2]["read_states"][0]["channel_id"] == "d1"
    dispatch("GUILD_DELETE", {"id": "g"})
    dispatch("MESSAGE_CREATE", {"id": "70", "channel_id": "c1", "guild_id": "g", "author": {"id": "77"}})
    assert pl.unread() == []

    # A partial READY lists only channels with new messages. Nothing more is asked for, and a channel without
    # a read mark is left alone, unless it has a ping for you.
    import oncord_api

    asked_for = []
    oncord_api.api = FakeApi({}, asked_for, record=PATH, fresh=True)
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
                    "channel_updates": [{"id": f"70{i}", "last_message_id": "9"} for i in range(5)],
                }
            ],
            "private_channels": [],
            "read_state": {
                "entries": [
                    {"id": "700", "last_message_id": "3"},
                    {"id": "701", "last_message_id": "0", "mention_count": 0},
                    {"id": "702", "last_message_id": None, "mention_count": 2},
                    {"id": "704", "last_message_id": "2"},
                ]
            },
        },
    )
    assert pl.unread() == [("700", "9"), ("702", "9"), ("704", "9")], pl.unread()
    # what Phoenix marks itself counts too
    send("POST", "/api/v9/channels/700/messages/9/ack", {"token": None})
    assert [c for c, _ in pl.unread()] == ["702", "704"]
    send("POST", "/api/v9/channels/700/messages/8/ack", {"manual": True, "mention_count": 0})
    assert [c for c, _ in pl.unread()] == ["700", "702", "704"]
    send("POST", "/api/v9/read-states/ack-bulk", {"read_states": [{"channel_id": "704", "message_id": "9"}]})
    calls.clear()
    asked = menu("server", NAME, "all", "5")
    assert asked.startswith("Mark 2 channels as read"), asked
    # read since the question, or newer than it: left alone
    dispatch("MESSAGE_ACK", {"channel_id": "700", "message_id": "9"})
    dispatch("MESSAGE_CREATE", {"id": "20", "channel_id": "702", "guild_id": "p", "author": {"id": "77"}})
    assert menu("server", NAME, "all-yes", "5") == "Done: 1 channel now read."
    assert [r for c in calls for r in c[2]["read_states"]] == [
        {"channel_id": "702", "message_id": "9", "read_state_type": 0}
    ]
    assert pl.unread() == [("702", "20")]
    assert asked_for == [], asked_for
    print("ReadAllNotifications parity ok")

    # The button under Home: the first click asks, a second one within the time is the yes
    file, told = pl.FILE.path, []
    pl.notify = told.append

    def button():
        return file.read_text(encoding="utf-8").split("\t")[1].strip()

    assert button() == "Read All"
    calls.clear()
    assert pl.on_button("Sure?") is None and calls == []  # nothing was asked
    assert pl.on_button("Read All").startswith("Mark 1 channel as read"), "the question"
    assert button() == "Sure?" and calls == []
    assert pl.on_button("Read All") is None and pl.on_button("Sure?") is None and calls == []  # a double click
    pl.question["since"] -= 2
    pl.on_command("click Sure?")
    assert wait_for(lambda: told == ["Done: 1 channel now read."]), told
    assert button() == "Read All" and len(calls) == 1 and pl.unread() == []
    assert pl.on_button("Read All") == "Nothing unread." and button() == "Read All"
    dispatch("MESSAGE_CREATE", {"id": "30", "channel_id": "702", "guild_id": "p", "author": {"id": "77"}})
    pl.ASK_FOR = 0.1
    pl.on_button("Read All")
    assert wait_for(lambda: button() == "Read All") and pl.question["ask"] is None and len(calls) == 1
    print("ReadAllNotifications button ok")


if __name__ == "__main__":
    test_parity_read_all_notifications()
