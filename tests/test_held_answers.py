# SPDX-License-Identifier: GPL-3.0-or-later
"""Answers held back while a plugin looks something up (later(), hold()): only that answer waits, it always
goes out in the end, and hold() stays within the plugin's per-minute limit. No network."""

import asyncio
import json
import pathlib
import sys
import threading
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from helpers import PATH, FakeApi

from parity_common import P, oncord, oncord_api, tflow, turn_on, tutils

import http_traffic
import plugin_tools
from discord_data import top_messages


def flow(path, data):
    f = tflow.tflow(resp=True)
    f.request = tutils.treq(method=b"GET", path=path.encode(), host="discord.com", port=443)
    f.request.headers["host"] = "discord.com"
    oncord.request(f)
    f.response = tutils.tresp(status_code=200, content=json.dumps(data).encode())
    f.response.headers["content-type"] = "application/json"
    return f


def reply(mid, ref):
    return {
        "id": mid,
        "channel_id": "5",
        "type": 19,
        "content": "re",
        "author": {"id": "8", "username": "b"},
        "message_reference": {"channel_id": "5", "message_id": ref},
    }


def test_held_answer_lets_traffic_through():
    v = P["ValidReply"]
    turn_on("ValidReply")
    gate = threading.Event()

    def original(*_):
        gate.wait(5)
        return 200, [{"id": "70", "channel_id": "5", "content": "late", "author": {"id": "1"}}]

    v.api = FakeApi({"/channels/5/messages?limit=1&around=70": original}, [], record=PATH)
    v.lookups._asked.clear()

    async def main():
        ticks = []

        async def tick():
            while True:
                ticks.append(time.monotonic())
                await asyncio.sleep(0.01)

        ticker = asyncio.ensure_future(tick())
        held = flow("/api/v9/channels/5/messages/search", {"messages": [[reply("71", "70")]], "total_results": 1})
        start = time.monotonic()
        oncord.response(held)  # on the loop: must come back at once
        assert time.monotonic() - start < 0.1 and held.intercepted
        other = flow("/api/v9/channels/6/messages", [{"id": "1", "channel_id": "6", "content": "x"}])
        oncord.response(other)  # another answer meanwhile: not held
        assert not other.intercepted and json.loads(other.response.content)[0]["content"] == "x"
        await asyncio.sleep(0.2)
        assert held.intercepted and len(ticks) > 5  # the loop kept running while it waited
        gate.set()
        await asyncio.wait_for(held.wait_for_resume(), 3)
        ticker.cancel()
        got = json.loads(held.response.content)["messages"][0][0]
        assert got["referenced_message"]["content"] == "late", got

    asyncio.run(main())


def test_held_answer_always_goes_out():
    kept = http_traffic.HOLD_LIMIT
    http_traffic.HOLD_LIMIT = 0.3
    try:

        async def main():
            data = {"messages": [], "a": 1}  # what on_response changed itself
            f = flow("/api/v9/channels/5/messages/search", {"messages": []})
            http_traffic._hold_answer(f, data, True, [(None, lambda: 1 / 0), (None, lambda: time.sleep(30))])
            assert f.intercepted
            start = time.monotonic()
            await asyncio.wait_for(f.wait_for_resume(), 2)
            assert time.monotonic() - start < 0.6 and json.loads(f.response.content)["a"] == 1

        asyncio.run(main())
    finally:
        http_traffic.HOLD_LIMIT = kept


def test_claim_and_hold():
    lock = threading.Lock()
    look = plugin_tools.Lookups(lock, per_minute=2)
    for k in "abc":
        look.add(k)
    assert look.claim("a") is True and look.claim("a") is False  # taken off the queue
    assert look.claim("b") is True and look.claim("c") is None  # c: over the limit, stays queued
    assert list(look._keys) == ["c"]
    # hold(): a few at a time, gives up after `seconds`, over-limit keys aren't waited for
    look = plugin_tools.Lookups(lock, per_minute=10)
    found, at_once, now = {}, [], [0]

    def get(k):
        now[0] += 1
        at_once.append(now[0])
        time.sleep(2 if k == "slow" else 0.2)
        found[k] = 1
        now[0] -= 1

    for k in ("a", "b", "c", "slow"):
        look.add(k)
    start = time.monotonic()
    assert plugin_tools.hold(look, ["a", "b", "c", "a"], get, found.__contains__) is True
    assert time.monotonic() - start < 0.5 and max(at_once) == 3
    start = time.monotonic()
    assert plugin_tools.hold(look, ["slow"], get, found.__contains__, seconds=0.4) is False
    assert 0.35 < time.monotonic() - start < 0.8
    full = plugin_tools.Lookups(lock, per_minute=1)
    full._asked.append(time.monotonic())
    full.add("x")
    start = time.monotonic()
    assert plugin_tools.hold(full, ["x"], get, found.__contains__) is False and time.monotonic() - start < 0.2
    assert list(full._keys) == ["x"]  # left for the worker


def test_pins_items():
    msg = {"id": "1", "channel_id": "5", "content": "x"}
    is_msg = lambda d: isinstance(d, dict) and "content" in d  # noqa: E731
    assert top_messages({"items": [{"message": msg, "pinned_at": "t"}, "junk"], "has_more": False}, is_msg) == [msg]
    assert top_messages({"ops": [{"items": [{"message": msg}]}]}, is_msg) == []
    assert oncord_api.APART_LISTS.match("/channels/1/messages/pins") and oncord_api.APART_LISTS.match(
        "/guilds/1/messages/search"
    )
    assert not oncord_api.APART_LISTS.match("/channels/1/messages")


if __name__ == "__main__":
    test_held_answer_lets_traffic_through()
    test_held_answer_always_goes_out()
    test_claim_and_hold()
    test_pins_items()
    print("held answers ok")
