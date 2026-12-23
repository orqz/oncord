# SPDX-License-Identifier: GPL-3.0-or-later
"""MutualGroupDMs, with no network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, answer, dispatch, menu, turn_on


def test_parity_mutual_group_dms():
    mg = P["MutualGroupDMs"]
    turn_on("MutualGroupDMs")
    assert mg.DESCRIPTION

    def groups(uid):
        return menu("user", "MutualGroupDMs", "groups", uid)

    # new READY: recipient_ids + users
    dispatch(
        "READY",
        {
            "user": {"id": ME},
            "users": [
                {"id": "77", "username": "bob", "global_name": "Bob"},
                {"id": "78", "username": "amy"},
                {"id": "79", "username": "zed"},
            ],
            "relationships": [{"id": "78", "type": 1, "nickname": "Amy N"}],
            "private_channels": [
                {"id": "g1", "type": 3, "name": "squad", "recipient_ids": ["77", "78"]},
                {"id": "g2", "type": 3, "name": None, "recipient_ids": ["77", "78", "79"]},
                {"id": "d1", "type": 1, "recipient_ids": ["77"]},
            ],
        },
    )
    assert groups("77") == "Group chats with Bob (2): squad, Bob, Amy N, zed", groups("77")
    assert groups("79") == "Group chats with zed (1): Bob, Amy N, zed"
    assert groups("80") == "You share no group chats with 80."

    # events
    dispatch(
        "CHANNEL_CREATE",
        {"id": "g3", "type": 3, "recipients": [{"id": "80", "username": "new"}, {"id": "77", "username": "bob"}]},
    )
    assert groups("80") == "Group chats with new (1): new, bob"
    dispatch("CHANNEL_RECIPIENT_ADD", {"channel_id": "g1", "user": {"id": "80", "username": "new"}})
    assert groups("80") == "Group chats with new (2): squad, new, bob"
    dispatch("CHANNEL_RECIPIENT_REMOVE", {"channel_id": "g2", "user": {"id": "79", "username": "zed"}})
    assert "no group chats" in groups("79")
    dispatch("CHANNEL_UPDATE", {"id": "g1", "type": 3, "name": "squad 2"})  # no member list: keep it
    assert "squad 2" in groups("77") and mg.groups["g1"]["recipients"] == ["77", "78", "80"]
    dispatch("CHANNEL_DELETE", {"id": "g1", "type": 3})
    assert "(2): " in groups("77") and "squad" not in groups("77")
    dispatch("CHANNEL_CREATE", {"id": "d5", "type": 1, "recipients": [{"id": "77", "username": "bob"}]})
    assert "(2): " in groups("77"), "a DM is no group"

    # a group without a name goes by a few of its people
    assert mg.group_name({"name": None, "recipients": ["1", "2", "3", "4", "5"]}) == "1, 2, 3 and 2 more"

    # old READY: full recipients
    dispatch(
        "READY",
        {
            "user": {"id": ME},
            "private_channels": [{"id": "g9", "type": 3, "recipients": [{"id": "55", "username": "old"}]}],
        },
    )
    assert groups("55") == "Group chats with old (1): old" and "no group chats" in groups("77")

    # the person menu's entry: their names, a few of them
    dispatch(
        "READY",
        {
            "user": {"id": ME},
            "users": [{"id": "77", "username": "bob", "global_name": "Bob"}],
            "private_channels": [
                {"id": f"g{i}", "type": 3, "name": f"group {i}", "recipient_ids": ["77"]} for i in range(7)
            ],
        },
    )
    assert (
        menu("user", "MutualGroupDMs", "groups", "77")
        == "Group chats with Bob (7): group 0, group 1, group 2, group 3, group 4 and 2 more"
    )
    assert menu("user", "MutualGroupDMs", "groups", "99") == "You share no group chats with 99."


def test_switched_on_later():
    turn_on()
    P["MutualGroupDMs"].groups.clear()
    dispatch(
        "READY",
        {
            "user": {"id": ME},
            "users": [{"id": "61", "username": "eve"}, {"id": "62", "username": "kim"}],
            "private_channels": [
                {"id": "91", "type": 1, "recipient_ids": ["61"]},
                {"id": "92", "type": 3, "name": "trio", "recipient_ids": ["62"]},
            ],
        },
    )
    turn_on("MutualGroupDMs")
    P["MutualGroupDMs"].on_switch(True)
    assert menu("user", "MutualGroupDMs", "groups", "61") == "You share no group chats with eve."
    assert menu("user", "MutualGroupDMs", "groups", "62") == "Group chats with kim (1): trio"


def test_profile():
    """The section in a profile: from Phoenix's own answer, with no request."""
    mg = P["MutualGroupDMs"]
    turn_on("MutualGroupDMs")
    mg.sections.clear()
    dispatch(
        "READY",
        {
            "user": {"id": ME},
            "users": [{"id": "31", "username": "ann", "avatar": "aa"}],
            "private_channels": [
                {"id": "301", "type": 3, "name": "squad", "icon": "ic", "recipient_ids": ["31"]},
                {"id": "302", "type": 3, "name": None, "recipient_ids": ["31"]},
            ],
        },
    )
    answer("/api/v9/users/31/profile", {"user": {"id": "31"}})
    line = mg.sections.path.read_text(encoding="utf-8").strip("\n").split("\t")
    assert line[:5] == ["31", "0", "r", "5", "Mutual Groups (2)"], line
    one, two = (i.split("\x1f") for i in line[5:])
    assert one[0] == "squad" and "channel-icons/301/ic" in one[1] and one[3] == "2 members", one
    assert two[0] == "ann" and "avatars/31/aa" in two[1], two
    dispatch("CHANNEL_DELETE", {"id": "301", "type": 3})
    assert "Mutual Groups (1)" in mg.sections.path.read_text(encoding="utf-8")


if __name__ == "__main__":
    test_profile()
    test_parity_mutual_group_dms()
    test_switched_on_later()
    print("MutualGroupDMs ok")
