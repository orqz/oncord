# SPDX-License-Identifier: GPL-3.0-or-later
"""core/open_channel.py: which channel is open, and lookups that wait for it. No network."""

import threading

from parity_common import dispatch, go_to, send, turn_on

import oncord_api
import oncord_guilds
import open_channel


def watch(**servers):
    """Phoenix wants the member lists of these channels (op 37)."""
    open_channel.on_send(
        37, {"subscriptions": {g: {"channels": dict.fromkeys(c, [[0, 99]])} for g, c in servers.items()}}
    )


def test_what_opens_a_channel():
    open_channel.reset()
    assert open_channel.current() is None and not open_channel.is_open(None) and open_channel.server() is None
    go_to("5")
    assert open_channel.current() == "5" and open_channel.is_open(5)
    send("POST", "/api/v9/channels/6/messages", {"content": "a forward"})
    send("GET", "/api/v9/channels/6/messages/pins")
    send("POST", "/api/v9/channels/6/messages/1/ack", {})  # "Mark as Read" in its menu
    watch(g=("6", "7"))
    assert open_channel.current() == "5"
    send("POST", "/api/v9/channels/6/typing")
    assert open_channel.current() == "6"
    send("POST", "/api/v9/channels/5/messages/1/ack", {})  # back in one that Phoenix still has
    assert open_channel.current() == "5"
    watch(g=("7",))
    assert open_channel.current() == "7"


def test_thread_beside_its_channel():
    open_channel.reset()
    oncord_guilds.on_dispatch(
        "GUILD_CREATE",
        {
            "id": "1",
            "channels": [{"id": "10", "type": 0}, {"id": "11", "type": 0, "parent_id": "9"}],
            "threads": [{"id": i, "type": 11, "parent_id": "10"} for i in ("12", "13")],
        },
    )
    for cid, both in (("10", ("10",)), ("12", ("10", "12")), ("13", ("10", "13")), ("11", ("11",)), ("12", ("12",))):
        go_to(cid)
        assert [c for c in ("10", "11", "12", "13") if open_channel.is_open(c)] == list(both), cid
    assert open_channel.server() == "1"


def test_lookups_wait_for_their_channel():
    open_channel.reset()
    turn_on("Dearrow")
    lock = threading.Lock()
    lookups = oncord_api.OpenLookups("Dearrow", lock)

    def add(key, mid, cid):
        with lock:
            lookups.add(key, {"id": mid, "channel_id": cid, "content": key, "reactions": [1]})

    def take():
        with lock:
            return lookups._take()

    def done(key):
        with lock:
            return sorted(m["id"] for m in lookups.done(key))

    add("old", "1", "5"), add("new", "2", "5"), add("both", "3", "6"), add("both", "4", "5"), add("gone", "7", "6")
    assert take() is None
    go_to("5")
    assert lookups._some.is_set() and lookups.next() == "both"  # the newest message in it first
    add("both", "8", "6")  # while it's looked up: the same answer does
    assert done("both") == ["3", "4", "8"]
    assert take() == "new" and take() == "old" and take() is None
    with lock:
        lookups.again("old")
    assert take() == "old" and done("old") == ["1"] and done("new") == ["2"]
    assert list(lookups._copies) == ["7"] and "reactions" not in lookups._copies["7"]
    dispatch("MESSAGE_UPDATE", {"id": "7", "channel_id": "6", "pinned": True})
    assert lookups._copies["7"]["pinned"] is True
    dispatch("MESSAGE_DELETE", {"id": "7", "channel_id": "6"})
    go_to("6")
    assert take() is None and not lookups._messages
    add("off", "9", "6")
    turn_on()
    assert take() is None and not lookups._copies and not lookups._messages, "off: nothing is asked for"


if __name__ == "__main__":
    test_what_opens_a_channel()
    test_thread_beside_its_channel()
    test_lookups_wait_for_their_channel()
    print("open channel ok")
