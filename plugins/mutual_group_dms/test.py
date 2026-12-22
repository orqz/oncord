# SPDX-License-Identifier: GPL-3.0-or-later
"""MutualGroupDMs, with no network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, dispatch, menu, turn_on

import oncord


def test_parity_mutual_group_dms():
    mg = P["MutualGroupDMs"]
    turn_on("MutualGroupDMs")
    assert mg.DESCRIPTION and mg.ENABLED_BY_DEFAULT is False

    def cmd(a):
        return oncord.plugin_command("MutualGroupDMs", a)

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
    out = cmd("<@77>")
    assert out.startswith("Group chats with <@77> (2):\n"), out
    assert "- squad, 3 people: https://discord.com/channels/@me/g1" in out
    assert "- Bob, Amy N, zed, 4 people:" in out and "d1" not in out, out
    assert "<@79> (1):" in cmd("79") and cmd("80") == "You share no group chats with <@80>."
    assert cmd(ME) == "That's you."

    # events
    dispatch(
        "CHANNEL_CREATE",
        {"id": "g3", "type": 3, "recipients": [{"id": "80", "username": "new"}, {"id": "77", "username": "bob"}]},
    )
    assert "- new, bob, 3 people:" in cmd("80"), cmd("80")
    dispatch("CHANNEL_RECIPIENT_ADD", {"channel_id": "g1", "user": {"id": "80", "username": "new"}})
    assert "<@80> (2):" in cmd("80")
    dispatch("CHANNEL_RECIPIENT_REMOVE", {"channel_id": "g2", "user": {"id": "79", "username": "zed"}})
    assert "no group chats" in cmd("79")
    dispatch("CHANNEL_UPDATE", {"id": "g1", "type": 3, "name": "squad 2"})  # no member list: keep it
    assert "- squad 2, 4 people:" in cmd("77"), cmd("77")
    dispatch("CHANNEL_DELETE", {"id": "g1", "type": 3})
    assert "<@77> (2):" in cmd("77") and "squad" not in cmd("77")
    dispatch("CHANNEL_CREATE", {"id": "d5", "type": 1, "recipients": [{"id": "77", "username": "bob"}]})
    assert "<@77> (2):" in cmd("77")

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
    assert "- old, 2 people:" in cmd("<@!55>") and "no group chats" in cmd("77")
    assert "Use:" in cmd("bob") and cmd("") is None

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
    print("MutualGroupDMs ok")


if __name__ == "__main__":
    test_parity_mutual_group_dms()
