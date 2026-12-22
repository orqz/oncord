# SPDX-License-Identifier: GPL-3.0-or-later
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import PATH, FakeApi  # noqa: E402

from parity_common import ME, P, answer, dispatch, notes, send, sent, set_setting, turn_on  # noqa: F401

import oncord


def test_parity_relationship_notifier():
    RN = "RelationshipNotifier"
    rn = P[RN]
    turn_on(RN)

    # settings: keys, defaults, texts
    assert rn.DESCRIPTION
    want = {
        "notices": (False, "Also put a banner at the top of the window, so you can't miss it"),
        "offlineRemovals": (True, "Reports at the start what you lost in the meantime"),
        "friends": (True, "Reports friends who removed you"),
        "friendRequestCancels": (True, "Reports friend requests that were taken back"),
        "servers": (True, "Reports servers you were removed from"),
        "groups": (True, "Reports groups you were removed from"),
    }
    assert list(rn.SETTINGS.defs) == list(want)
    for k, (default, desc) in want.items():
        d = rn.SETTINGS.defs[k]
        assert d["type"] == "bool" and d["default"] is default and d["description"] == desc and d["label"], k
        assert rn.SETTINGS.get(k) is default

    def ready(rels, guilds, groups, users=()):
        notes.clear()
        dispatch(
            "READY",
            {
                "user": {"id": ME, "username": "me"},
                "users": list(users),
                "relationships": rels,
                "guilds": guilds,
                "private_channels": groups,
            },
        )

    USERS = [
        {"id": "7", "username": "bob1987", "global_name": "Bob", "discriminator": "0"},
        {"id": "8", "username": "amy", "discriminator": "0"},
        {"id": "9", "username": "oldie", "discriminator": "1234"},
        {"id": "10", "username": "req", "discriminator": "0"},
        {"id": "11", "username": "req2", "discriminator": "0"},
    ]
    GROUP = {"id": "900", "type": 3, "name": None, "recipient_ids": ["7", "8"]}
    ready(
        [
            {"id": "7", "type": 1},
            {"id": "8", "type": 1},
            {"id": "9", "type": 1},
            {"id": "10", "type": 3},
            {"id": "11", "type": 3},
        ],
        [
            {"id": "500", "properties": {"name": "Gaymer Bears"}},
            {"id": "501", "name": "Old"},
            {"id": "502", "name": "Gone"},
        ],
        [GROUP, {"id": "901", "type": 3, "name": "squad"}],
        USERS,
    )
    assert notes == [], "first start: nothing saved yet"
    assert rn.groups["900"] == "bob1987, amy", "unnamed group = recipient usernames"

    # live: friend removes you (username, not display name; no emoji/bold)
    dispatch("RELATIONSHIP_REMOVE", {"id": "7", "type": 1})
    assert notes == ["bob1987 unfriended you."], notes
    dispatch("RELATIONSHIP_REMOVE", {"id": "9", "type": 1})
    assert notes[-1] == "oldie#1234 unfriended you.", notes
    # friend request cancelled (type 3)
    dispatch("RELATIONSHIP_REMOVE", {"id": "10", "type": 3})
    assert notes[-1] == "req took back their friend request.", notes
    # you remove someone yourself: nothing
    notes.clear()
    send("DELETE", "/api/v9/users/@me/relationships/8")
    dispatch("RELATIONSHIP_REMOVE", {"id": "8", "type": 1})
    assert notes == []
    # server: outage is not a removal; leaving yourself is not; a kick is
    dispatch("GUILD_DELETE", {"id": "500", "unavailable": True})
    send("DELETE", "/api/v9/users/@me/guilds/501")
    dispatch("GUILD_DELETE", {"id": "501"})
    assert notes == []
    dispatch("GUILD_DELETE", {"id": "502"})
    assert notes == ["You're out of the server Gone (kicked, banned or it was deleted)."], notes
    dispatch("CHANNEL_DELETE", {"id": "900", "type": 3})
    assert notes[-1] == "Someone took you out of the group DM bob1987, amy.", notes

    # settings off: no message
    set_setting(RN, "friends", False)
    set_setting(RN, "servers", False)
    set_setting(RN, "groups", False)
    set_setting(RN, "friendRequestCancels", False)
    dispatch("RELATIONSHIP_ADD", {"id": "12", "type": 1, "user": {"id": "12", "username": "zed", "discriminator": "0"}})
    dispatch("RELATIONSHIP_ADD", {"id": "13", "type": 3, "user": {"id": "13", "username": "rq", "discriminator": "0"}})
    dispatch("GUILD_CREATE", {"id": "503", "name": "New"})
    dispatch("CHANNEL_CREATE", {"id": "902", "type": 3, "name": "g2"})
    notes.clear()
    dispatch("RELATIONSHIP_REMOVE", {"id": "12", "type": 1})
    dispatch("RELATIONSHIP_REMOVE", {"id": "13", "type": 3})
    dispatch("GUILD_DELETE", {"id": "503"})
    dispatch("CHANNEL_DELETE", {"id": "902", "type": 3})
    assert notes == [], notes
    for k in ("friends", "servers", "groups", "friendRequestCancels"):
        set_setting(RN, k, True)

    # RELATIONSHIP_UPDATE: an incoming request becomes a friend
    dispatch("RELATIONSHIP_ADD", {"id": "14", "type": 3, "user": {"id": "14", "username": "pal", "discriminator": "0"}})
    dispatch("RELATIONSHIP_UPDATE", {"id": "14", "type": 1})
    assert "14" in rn.friends and "14" not in rn.requests

    # offline removals: saved per account in config
    known = json.loads(oncord.CONFIG.read_text(encoding="utf-8"))["config"][RN]["known"][ME]
    assert (
        known["guilds"] == {"500": "Gaymer Bears"}
        and set(known["friends"]) == {"14"}
        and known["requests"] == {"11": "req2"}
    )
    assert known["groups"] == {"901": "squad"}
    dispatch("RELATIONSHIP_ADD", {"id": "15", "type": 3, "user": {"id": "15", "username": "acc", "discriminator": "0"}})
    # next start: squad, Gaymer Bears (not in an outage), pal and both requests are gone; 15 is now a friend
    ready([{"id": "15", "type": 1}], [], [], [{"id": "15", "username": "acc", "discriminator": "0"}])
    assert notes == [
        "While you were away, pal stopped being your friend.",
        "While you were away, req2 took back their friend request.",
        "While you were away, you left or lost the server Gaymer Bears.",
        "While you were away, the group DM squad dropped you.",
    ], notes
    # a server in an outage at READY isn't "gone"
    dispatch("GUILD_CREATE", {"id": "600", "name": "Flaky"})
    ready([{"id": "15", "type": 1}], [{"id": "600", "unavailable": True}], [])
    assert notes == [], notes
    # each kind has its own switch, also for what happened while away
    dispatch("CHANNEL_CREATE", {"id": "910", "type": 3, "name": "quiet"})
    set_setting(RN, "groups", False)
    ready([{"id": "15", "type": 1}], [], [])
    assert notes == ["While you were away, you left or lost the server Flaky."], notes
    set_setting(RN, "groups", True)
    # unnamed groups: a few of the people in it, then how many more; people without a known name are only counted
    crowd = [{"id": str(i), "username": f"u{i}"} for i in range(20, 26)]
    assert rn.group_name({"recipients": crowd}) == "u20, u21, u22, u23 and 2 more"
    assert rn.group_name({"recipient_ids": ["20", "99"]}) == "u20 and 1 more"
    assert rn.group_name({"recipient_ids": []}) == "without a name"
    # offlineRemovals off: no diff
    dispatch("GUILD_CREATE", {"id": "601", "name": "X"})
    set_setting(RN, "offlineRemovals", False)
    ready([], [], [])
    assert notes == [], notes
    # another account has its own lists
    set_setting(RN, "offlineRemovals", True)
    notes.clear()
    dispatch("READY", {"user": {"id": "43"}, "relationships": [], "guilds": [], "private_channels": []})
    assert notes == []
    set_setting(RN, "notices", True)

    import time

    import oncord_api

    asked = []
    oncord_api.api = FakeApi(
        {"/users/@me/guilds": (200, [{"id": "700", "name": "Night Owls"}, {"id": "701", "name": "Chess"}])},
        asked,
        record=PATH,
        fresh=True,
    )
    oncord_api._guild_names["at"] = -1e9
    dispatch("GUILD_CREATE", {"id": "702", "properties": {"name": "Seen Earlier"}, "channels": []})
    ready(
        [],
        [
            {"id": "700", "data_mode": "partial", "partial_updates": {}, "channel_updates": []},
            {"id": "701", "data_mode": "partial", "partial_updates": {}, "channel_updates": []},
            {"id": "702", "data_mode": "partial", "partial_updates": {}, "channel_updates": []},
        ],
        [],
    )
    assert rn.guilds["702"] == "Seen Earlier", rn.guilds  # the shared view saw its GUILD_CREATE
    end = time.time() + 3
    while rn.guilds.get("700") != "Night Owls" and time.time() < end:
        time.sleep(0.02)
    assert rn.guilds == {"700": "Night Owls", "701": "Chess", "702": "Seen Earlier"}, rn.guilds
    assert asked == ["/users/@me/guilds"], asked
    dispatch("GUILD_UPDATE", {"id": "701", "name": "Chess Club"})
    dispatch("GUILD_DELETE", {"id": "701"})
    assert notes[-1] == "You're out of the server Chess Club (kicked, banned or it was deleted).", notes
    # switched on after READY: it starts from the servers the shared view has seen
    rn.guilds.clear()
    rn.me[0] = None
    turn_on()
    dispatch("GUILD_CREATE", {"id": "703", "name": "Later"})
    turn_on(RN)
    dispatch("MESSAGE_CREATE", {"id": "1", "channel_id": "5", "author": {"id": "7"}})
    assert rn.guilds.get("703") == "Later" and rn.guilds.get("700") == "Night Owls", rn.guilds
    dispatch("GUILD_DELETE", {"id": "703"})
    assert notes[-1] == "You're out of the server Later (kicked, banned or it was deleted).", notes
    print("RelationshipNotifier parity ok")


if __name__ == "__main__":
    test_parity_relationship_notifier()
