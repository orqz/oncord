# SPDX-License-Identifier: GPL-3.0-or-later
"""ValidUser: unknown mentions get their user. No network."""

import json
import pathlib
import sys
import time
from types import SimpleNamespace

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import PATH, FakeApi  # noqa: E402

from parity_common import ME, P, answer, dispatch, menu, sent, shows, turn_on  # noqa: E402

import discord_users  # noqa: E402
import gateway
import oncord_api


def test_parity_valid_user():
    N = "ValidUser"
    v = P[N]
    assert v.DESCRIPTION
    assert v.RESTART_NEEDED is False
    A, B, GONE, OLD = "111111111111111111", "222222222222222222", "333333333333333333", "444444444444444444"
    asked = []
    oncord_api.api = FakeApi(
        {
            f"/users/{GONE}/profile": (403, None),
        },
        asked,
        record=PATH,
        fresh=True,
    )
    # OLD was in an answer ValidUser doesn't read itself (your friends list): the shared lookup knows them
    discord_users.on_answer(
        "/users/@me/relationships", [{"id": OLD, "type": 1, "user": {"id": OLD, "username": "old"}}]
    )

    turn_on(N)
    dispatch("GUILD_MEMBER_ADD", {"guild_id": "9", "user": {"id": A, "username": "ay", "global_name": "Ay"}})
    dispatch(
        "MESSAGE_CREATE",
        {"id": "50", "channel_id": "5", "guild_id": "9", "content": "x", "author": {"id": "7", "username": "s"}},
    )

    # known user: added at once; your own id never; one already in mentions left alone
    m = dispatch(
        "MESSAGE_CREATE",
        {
            "id": "1",
            "channel_id": "5",
            "guild_id": "9",
            "author": {"id": "7", "username": "s"},
            "content": f"hi <@{A}> <@!{A}> and <@{ME}>",
            "mentions": [],
        },
    )
    assert [u["id"] for u in m["mentions"]] == [A] and m["mentions"][0]["global_name"] == "Ay"
    assert not asked

    # unknown: a stand-in, so that a click on the mention opens the profile, and nobody is asked for, however it arrives
    n = len(sent)
    text = {
        "id": "2",
        "channel_id": "5",
        "guild_id": "9",
        "author": {"id": "7", "username": "s"},
        "content": f"<@{B}> <@{GONE}>",
        "mentions": [],
        "reactions": [{"count": 1}],
        "embeds": [{"description": f"by <@{OLD}>"}],
    }
    m = dispatch("MESSAGE_CREATE", dict(text, mentions=[]))
    names = {u["id"]: u["username"] for u in m["mentions"]}
    assert names == {OLD: "old", B: "unknown-user", GONE: "unknown-user"}, "known people are added at once"
    listed = [dict(text, id=i, channel_id="6", mentions=[]) for i in ("3", "4")]
    answer("/api/v9/channels/6/messages", listed)
    answer("/api/v9/channels/6/messages/pins", {"items": [{"message": dict(listed[0], id="30")}], "has_more": False})
    answer("/api/v9/guilds/9/messages/search?content=a", {"messages": [[dict(listed[0], id="31")]]})
    time.sleep(0.3)
    assert not asked and len(sent) == n
    assert shows("message", N, "names", "2") and not shows("message", N, "names", "1")

    # Phoenix asks for the members in a message: not for the stand-ins
    def members(*ids):
        frame = SimpleNamespace(content=json.dumps({"op": 8, "d": {"guild_id": ["9"], "user_ids": ids}}).encode())
        return None if gateway.on_client_message(frame) else json.loads(frame.content)["d"]["user_ids"]

    assert members("7", B) == ["7"] and members("7") == ["7"] and members(B, GONE) is None

    # a click on the mention: Phoenix asks for the profile itself, and that names them everywhere
    dispatch("MESSAGE_UPDATE", {"id": "3", "channel_id": "6", "pinned": True})  # meanwhile: a change, an edit, a delete
    dispatch("MESSAGE_UPDATE", dict(text, id="4", channel_id="6", content="edited", embeds=[], mentions=[]))
    bee = {"id": B, "username": "bee", "global_name": "Bee", "avatar": "h", "email": "x"}
    answer(f"/api/v9/users/{B}/profile", {"user": bee})
    ups = {d["id"]: d for e, d in sent[n:] if e == "MESSAGE_UPDATE"}
    assert members(B) == [B], "a real one again"
    assert not asked and "4" not in ups, "an edited message isn't brought back"
    names = {u["id"]: u["username"] for u in ups["2"]["mentions"]}
    assert names == {B: "bee", OLD: "old", GONE: "unknown-user"} and "reactions" not in ups["2"]
    assert "email" not in [u for u in ups["2"]["mentions"] if u["id"] == B][0]
    assert ups["2"]["guild_id"] == "9" and ups["3"]["pinned"] is True

    # the menu entry asks for the rest, with the request that works for user accounts
    assert menu("message", N, "names", "5", "2") == "Discord doesn't say who that is."
    assert asked == [f"/users/{GONE}/profile"], asked  # never GET /users/{id}: user accounts get 403
    m = dispatch("MESSAGE_CREATE", dict(text, id="7", content=f"<@{GONE}>", embeds=[], mentions=[]))
    assert m["mentions"] == [], "Discord won't show them: left to Phoenix"
    assert not shows("message", N, "names", "2") and not shows("message", N, "names", "3"), "not asked for again"
    C = "666666666666666666"
    oncord_api.api = FakeApi({f"/users/{C}/profile": (0, None)}, asked, record=PATH)
    dispatch("MESSAGE_CREATE", dict(text, id="9", content=f"<@{C}>", embeds=[], mentions=[]))
    assert "Try again" in menu("message", N, "names", "5", "9") and shows("message", N, "names", "9")
    oncord_api.api = FakeApi({f"/users/{C}/profile": (200, {"user": {"id": C, "username": "cee"}})}, asked, record=PATH)
    n = len(sent)
    assert menu("message", N, "names", "5", "9") is None
    assert [d["mentions"][0]["username"] for _e, d in sent[n:]] == ["cee"]

    # the mouse rests on a message: one person, and never twice
    D, F = "777777777777777777", "888888888888888888"
    oncord_api.api = FakeApi({f"/users/{D}/profile": (200, {"user": {"id": D, "username": "dee"}})}, asked, record=PATH)
    dispatch("MESSAGE_CREATE", dict(text, id="10", content=f"<@{D}> <@{F}>", embeds=[], mentions=[]))
    k = len(asked)
    assert shows("hover", N, "names", "10")
    menu("hover", N, "names", "0", "10")
    assert asked[k:] == [f"/users/{D}/profile"], asked[k:]
    dispatch("MESSAGE_CREATE", dict(text, id="11", content=f"<@{D}>", embeds=[], mentions=[]))
    assert not shows("hover", N, "names", "11")

    # known now: at once, also in search
    found = answer("/api/v9/guilds/9/messages/search?content=a", {"messages": [[dict(text, id="8", mentions=[])]]})
    assert B in [u["id"] for u in found["messages"][0][0]["mentions"]]
    print("ValidUser ok")


if __name__ == "__main__":
    test_parity_valid_user()
