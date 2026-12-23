# SPDX-License-Identifier: GPL-3.0-or-later
"""ValidReply: missing originals are filled in. No network."""

import pathlib
import sys
import time
from types import SimpleNamespace

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import PATH, FakeApi  # noqa: E402

from parity_common import P, answer, dispatch, sent, turn_on  # noqa: E402

from oncord_api import Later  # noqa: E402


def test_parity_valid_reply():
    N = "ValidReply"
    v = P[N]
    assert v.DESCRIPTION
    assert v.RESTART_NEEDED is False
    asked = []
    ORIG = {
        "id": "10",
        "channel_id": "5",
        "content": "original",
        "author": {"id": "7", "username": "a"},
        "referenced_message": {"id": "0"},
    }
    v.api = FakeApi(
        {
            "/channels/5/messages?limit=1&around=10": lambda *_: (200, [dict(ORIG)]),
            "/channels/5/messages?limit=1&around=11": lambda *_: (
                200,
                [{"id": "12", "channel_id": "5", "content": "another"}],
            ),
        },  # 11 is gone: Discord answers with the closest message
        asked,
        record=PATH,
    )

    def reply(mid, ref, **kw):
        m = {
            "id": mid,
            "channel_id": "5",
            "type": 19,
            "content": "re",
            "author": {"id": "8", "username": "b"},
            "message_reference": {"channel_id": "5", "message_id": ref},
        }
        m.update(kw)
        return m

    def late(m):
        """The new message after what the proxy does with later(): run its work, then send it on."""
        res = v.on_dispatch("MESSAGE_CREATE", m)
        assert isinstance(res, Later), res
        res.work()
        return m

    turn_on(N)
    # a reply that has its original (or null) is left alone, forwards too
    assert dispatch("MESSAGE_CREATE", reply("1", "10", referenced_message=None))["referenced_message"] is None
    fwd = reply("2", "10", type=0, message_reference={"type": 1, "channel_id": "5", "message_id": "10"})
    assert "referenced_message" not in dispatch("MESSAGE_CREATE", fwd)
    # followed from another server, a thread's first message, a reply that points to another channel
    ref = {"type": 0, "guild_id": "1", "channel_id": "6", "message_id": "10"}
    others = [
        reply("20", "10", type=0, flags=2, message_reference=ref),
        reply("21", "10", type=21, message_reference=ref),
        reply("22", "10", message_reference=ref),
    ]
    for other in others:
        assert "referenced_message" not in dispatch("MESSAGE_CREATE", other)
    assert v.on_response(SimpleNamespace(method="GET", oncord_path="/channels/5/messages"), others) is False
    assert not asked

    # missing: the message waits for the original. Never repaired with an update, Phoenix ignores that
    n = len(sent)
    m = late(reply("3", "10"))
    assert m["referenced_message"]["content"] == "original" and "referenced_message" not in m["referenced_message"]
    assert len(sent) == n

    # now cached: filled at once
    m = dispatch("MESSAGE_CREATE", reply("4", "10"))
    assert m["referenced_message"]["id"] == "10" and asked.count("/channels/5/messages?limit=1&around=10") == 1

    # an update can't show it, so nothing is asked for one
    k = len(asked)
    assert "referenced_message" not in dispatch("MESSAGE_UPDATE", reply("4", "12")) and len(asked) == k

    # deleted original: null
    assert late(reply("5", "11"))["referenced_message"] is None
    assert dispatch("MESSAGE_CREATE", reply("6", "11"))["referenced_message"] is None

    # history: found in the same page with no request
    k = len(asked)
    page = answer(
        "/api/v9/channels/5/messages",
        [reply("7", "20"), {"id": "20", "channel_id": "5", "content": "in page", "author": {"id": "1"}}],
    )
    assert page[0]["referenced_message"]["content"] == "in page" and len(asked) == k

    # search and pins wait for the originals, a few at once
    def original(mid, delay=0.0):
        def answer_(*_):
            time.sleep(delay)
            return 200, [{"id": mid, "channel_id": "5", "content": "o" + mid, "author": {"id": "1"}}]

        return answer_

    v.api = FakeApi(
        {f"/channels/5/messages?limit=1&around={i}": original(str(i), 0.4) for i in (30, 31, 32)}
        | {"/channels/5/messages?limit=1&around=33": original("33", 3)},
        asked,
        record=PATH,
    )
    v.lookups._asked.clear()
    start = time.monotonic()
    found = answer(
        "/api/v9/guilds/9/messages/search",
        {"messages": [[reply("50", "30")], [reply("51", "31")], [reply("52", "32")]], "total_results": 3},
    )
    took = time.monotonic() - start
    assert [m[0]["referenced_message"]["content"] for m in found["messages"]] == ["o30", "o31", "o32"], found
    assert took < 1.0, took  # three at once (0.4 s each), not one after another
    pins = answer("/api/v9/channels/5/messages/pins", {"items": [{"message": reply("53", "30")}], "has_more": False})
    assert pins["items"][0]["message"]["referenced_message"]["content"] == "o30"
    # never more than 1.5 s: what's slower stays as before, and is right next time
    start = time.monotonic()
    slow = answer("/api/v9/channels/5/messages/search", {"messages": [[reply("54", "33")]], "total_results": 1})
    assert 1.4 < time.monotonic() - start < 2.0 and "referenced_message" not in slow["messages"][0][0]
    until = time.monotonic() + 5
    while "33" not in v.cache and time.monotonic() < until:
        time.sleep(0.02)
    again = answer("/api/v9/channels/5/messages", [reply("54", "33")])
    assert again[0]["referenced_message"]["content"] == "o33" and len(sent) == n
    # a channel's history and a new message wait too, 1 s at most
    v.api = FakeApi(
        {"/channels/5/messages?limit=1&around=34": original("34", 0.2)}
        | {f"/channels/5/messages?limit=1&around={i}": original(str(i), 2) for i in (36, 37)},
        asked,
        record=PATH,
    )
    page = answer("/api/v9/channels/5/messages", [reply("55", "34")])
    assert page[0]["referenced_message"]["content"] == "o34"
    for slow in (
        lambda: answer("/api/v9/channels/5/messages", [reply("57", "36")])[0],
        lambda: late(reply("58", "37")),
    ):
        start = time.monotonic()
        assert "referenced_message" not in slow()
        assert 0.9 < time.monotonic() - start < 1.4
    # within the per-minute cap: over it, the answer doesn't wait at all
    v.api = FakeApi({"/channels/5/messages?limit=1&around=35": original("35")}, asked, record=PATH)
    v.lookups._asked.extend([time.monotonic()] * v.PER_MINUTE)
    k = len(asked)
    start = time.monotonic()
    capped = answer("/api/v9/channels/5/messages/search", {"messages": [[reply("56", "35")]], "total_results": 1})
    assert time.monotonic() - start < 0.3 and "referenced_message" not in capped["messages"][0][0]
    v.lookups._asked.clear()
    time.sleep(0.3)
    assert len(asked) == k and not v.lookups._keys  # nor is it asked for later, when it can't show any more
    # told to slow down: nothing more is asked until then
    v.api = FakeApi(
        {"/channels/5/messages?limit=1&around=38": lambda *_: (429, {"retry_after": 30})}, asked, record=PATH
    )
    late(reply("59", "38"))
    k = len(asked)
    late(reply("60", "39"))
    assert len(asked) == k
    v.quiet_until = 0.0
    print("ValidReply ok")


if __name__ == "__main__":
    test_parity_valid_reply()
