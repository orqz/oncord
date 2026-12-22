# SPDX-License-Identifier: GPL-3.0-or-later
"""ValidUser: unknown mentions get their user. No network."""

import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import PATH, FakeApi, wait_until  # noqa: E402

from parity_common import ME, P, answer, dispatch, sent, turn_on  # noqa: E402

import discord_users  # noqa: E402
import oncord_api


def test_parity_valid_user():
    N = "ValidUser"
    v = P[N]
    assert v.DESCRIPTION
    assert v.ENABLED_BY_DEFAULT is False and v.RESTART_NEEDED is False
    A, B, GONE, OLD = "111111111111111111", "222222222222222222", "333333333333333333", "444444444444444444"
    asked = []
    oncord_api.api = FakeApi(
        {
            f"/users/{B}/profile": (
                200,
                {"user": {"id": B, "username": "bee", "global_name": "Bee", "avatar": "h", "email": "x"}},
            ),
            f"/users/{OLD}/profile": (403, None),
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

    n = len(sent)
    m = dispatch(
        "MESSAGE_CREATE",
        {
            "id": "2",
            "channel_id": "5",
            "guild_id": "9",
            "author": {"id": "7", "username": "s"},
            "content": f"<@{B}> <@{GONE}>",
            "mentions": [],
            "reactions": [{"count": 1}],
            "embeds": [{"description": f"by <@{OLD}>"}],
        },
    )
    assert m["mentions"] == []
    wait_until(lambda: f"/users/{GONE}/profile" in asked and len([1 for e, d in sent[n:] if d["id"] == "2"]) >= 2, 200)
    ups = [d for e, d in sent[n:] if e == "MESSAGE_UPDATE" and d["id"] == "2"]
    last = ups[-1]
    ids = [u["id"] for u in last["mentions"]]
    assert B in ids and OLD in ids and GONE not in ids and "reactions" not in last
    assert "email" not in [u for u in last["mentions"] if u["id"] == B][0]
    assert f"/users/{OLD}/profile" not in asked, "known people aren't asked for"
    assert all(p.endswith("/profile") for p in asked), asked  # never GET /users/{id}: user accounts get 403

    k = len(asked)
    h = answer(
        "/api/v9/channels/6/messages",
        [
            {
                "id": "3",
                "channel_id": "6",
                "author": {"id": "7", "username": "s"},
                "content": f"<@{B}> <@{GONE}>",
                "mentions": [],
            }
        ],
    )
    time.sleep(0.1)
    assert [u["id"] for u in h[0]["mentions"]] == [B] and len(asked) == k

    n = len(sent)
    answer(
        "/api/v9/channels/5/messages",
        [
            {
                "id": "4",
                "channel_id": "5",
                "author": {"id": "7", "username": "s"},
                "content": "<@555555555555555555>",
                "mentions": [],
            }
        ],
    )
    time.sleep(0.2)
    s = answer(
        "/api/v9/guilds/9/messages/search?content=a",
        {
            "messages": [
                [
                    {
                        "id": "8",
                        "channel_id": "5",
                        "author": {"id": "7", "username": "s"},
                        "content": f"<@{A}>",
                        "mentions": [],
                    }
                ]
            ]
        },
    )
    assert s["messages"][0][0]["mentions"][0]["id"] == A

    C, D = "666666666666666666", "777777777777777777"

    def profile(uid, delay):
        def answer_(*_):
            time.sleep(delay)
            return 200, {"user": {"id": uid, "username": "u" + uid[:2]}}

        return answer_

    oncord_api.api = FakeApi(
        {f"/users/{C}/profile": profile(C, 0.3), f"/users/{D}/profile": profile(D, 3)}, asked, record=PATH
    )
    msg = {"id": "9", "channel_id": "5", "author": {"id": "7", "username": "s"}, "content": f"<@{C}>", "mentions": []}
    p = answer("/api/v9/channels/5/messages/pins", {"items": [{"message": msg}], "has_more": False})
    assert [u["id"] for u in p["items"][0]["message"]["mentions"]] == [C]
    n = len(sent)
    start = time.monotonic()
    s = answer("/api/v9/channels/5/messages/search", {"messages": [[dict(msg, id="10", content=f"<@{D}>")]]})
    assert 1.4 < time.monotonic() - start < 2.0 and s["messages"][0][0]["mentions"] == []
    wait_until(lambda: any(d["id"] == "10" for e, d in sent[n:]), 200)
    print("ValidUser ok")


if __name__ == "__main__":
    test_parity_valid_user()
